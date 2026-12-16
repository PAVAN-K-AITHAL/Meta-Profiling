// loadgen sends load to one service and prints one line of JSON.
//
// Open loop (-rate > 0): requests have Poisson arrival times fixed in advance
// by -seed. Latency counts from the *intended* arrival, so a slow server
// cannot hide queueing by delaying later requests (coordinated omission).
// Closed loop (-rate 0): each connection sends as fast as it gets answers.
package main

import (
	"bufio"
	"context"
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"math"
	"math/rand"
	"net"
	"net/http"
	"os"
	"runtime"
	"sort"
	"sync"
	"time"

	_ "github.com/lib/pq"
)

// A client issues the k-th request and reports failure.
type client func(k int) error

func httpClient(url string) client {
	c := &http.Client{Transport: &http.Transport{MaxIdleConnsPerHost: 1}, Timeout: 10 * time.Second}
	return func(k int) error {
		resp, err := c.Get(fmt.Sprintf("%s?k=%d", url, k%1000))
		if err != nil {
			return err
		}
		defer resp.Body.Close()
		n, err := io.Copy(io.Discard, resp.Body)
		if err != nil {
			return err
		}
		if resp.StatusCode != 200 || n < 100 {
			return fmt.Errorf("status %d, %d bytes", resp.StatusCode, n)
		}
		return nil
	}
}

func redisClient(first bool) client {
	conn, err := net.Dial("tcp", "redis:6379")
	if err != nil {
		log.Fatal(err)
	}
	r := bufio.NewReader(conn)
	value := string(make([]byte, 128))
	do := func(k int, write bool) error {
		key := fmt.Sprintf("key:%05d", k%10000)
		cmd := fmt.Sprintf("*2\r\n$3\r\nGET\r\n$%d\r\n%s\r\n", len(key), key)
		if write {
			cmd = fmt.Sprintf("*3\r\n$3\r\nSET\r\n$%d\r\n%s\r\n$%d\r\n%s\r\n", len(key), key, len(value), value)
		}
		if _, err := io.WriteString(conn, cmd); err != nil {
			return err
		}
		line, err := r.ReadString('\n')
		if err != nil {
			return err
		}
		if line[0] == '-' {
			return fmt.Errorf("redis: %s", line)
		}
		if line[0] == '$' {
			var n int
			fmt.Sscanf(line[1:], "%d", &n)
			if n != len(value) {
				return fmt.Errorf("redis: key missing")
			}
			_, err = r.Discard(n + 2)
		}
		return err
	}
	for k := 0; first && k < 10000; k++ { // fill the key space once
		if err := do(k, true); err != nil {
			log.Fatal(err)
		}
	}
	return func(k int) error { return do(k, k%10 == 0) } // 10% writes
}

func pgClient() client {
	db, err := sql.Open("postgres", "postgres://postgres:bench@postgres/bench?sslmode=disable")
	if err != nil {
		log.Fatal(err)
	}
	db.SetMaxOpenConns(1)
	st, err := db.Prepare("SELECT status, count(*), sum(amount) FROM orders WHERE user_id = $1 GROUP BY status")
	if err != nil {
		log.Fatal(err)
	}
	return func(k int) error {
		rows, err := st.Query((k * 7907) % 20000)
		if err != nil {
			return err
		}
		defer rows.Close()
		found := false
		for rows.Next() {
			found = true
			var s string
			var n int
			var sum float64
			if err := rows.Scan(&s, &n, &sum); err != nil {
				return err
			}
		}
		if !found { // a wrong answer must not count as served work
			return fmt.Errorf("query returned no rows: %v", rows.Err())
		}
		return rows.Err()
	}
}

func newClient(target string, first bool) client {
	switch target {
	case "nginx":
		return httpClient("http://nginx/")
	case "goapi":
		return httpClient("http://goapi:8080/compute")
	case "javaapi":
		return httpClient("http://javaapi:8080/work")
	case "redis":
		return redisClient(first)
	case "postgres":
		return pgClient()
	}
	log.Fatalf("unknown target %q", target)
	return nil
}

func main() {
	target := flag.String("target", "", "service name")
	rate := flag.Float64("rate", 0, "requests/s (0 = closed loop)")
	conns := flag.Int("conns", 32, "connections")
	warm := flag.Duration("warmup", 2*time.Second, "unrecorded start")
	dur := flag.Duration("duration", 10*time.Second, "recorded part")
	seed := flag.Int64("seed", 1, "arrival-time seed")
	flag.Parse()

	if *target == "" { // container entry point: wait to be exec'd into
		for {
			time.Sleep(time.Hour)
		}
	}
	clients := make([]client, *conns)
	for i := range clients {
		clients[i] = newClient(*target, i == 0)
	}
	for i := range clients { // connect before the clock starts
		if err := clients[i](i); err != nil {
			log.Fatal(err)
		}
	}

	type arrival struct {
		k  int
		at time.Time
	}
	queue := make(chan arrival, 1<<20)
	lat := make([][]float64, *conns)
	total, errs := make([]int, *conns), make([]int, *conns)
	last := make([]time.Time, *conns)
	start := time.Now()
	recFrom, end := start.Add(*warm), start.Add(*warm+*dur)
	ctx, cancel := context.WithDeadline(context.Background(), end)
	defer cancel()

	var wg sync.WaitGroup
	for i := 0; i < *conns; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			one := func(k int, from time.Time) {
				err := clients[i](k)
				now := time.Now()
				total[i]++
				last[i] = now
				if err != nil {
					if errs[i]++; errs[i] == 1 {
						fmt.Fprintln(os.Stderr, "request failed:", err)
					}
				} else if !from.Before(recFrom) && (*rate > 0 || now.Before(end)) {
					lat[i] = append(lat[i], now.Sub(from).Seconds()*1e3)
				}
			}
			if *rate > 0 {
				for a := range queue {
					one(a.k, a.at)
				}
				return
			}
			rng := rand.New(rand.NewSource(*seed*1000 + int64(i)))
			for ctx.Err() == nil {
				one(rng.Intn(1<<30), time.Now())
			}
		}(i)
	}
	if *rate > 0 {
		runtime.LockOSThread()
		rng := rand.New(rand.NewSource(*seed))
		at := start
		for {
			at = at.Add(time.Duration(rng.ExpFloat64() / *rate * 1e9))
			if at.After(end) {
				break
			}
			if d := time.Until(at) - 100*time.Microsecond; d > 0 {
				time.Sleep(d)
			}
			for time.Now().Before(at) { // spin the last stretch: timers are coarse
			}
			queue <- arrival{rng.Intn(1 << 30), at}
		}
		close(queue)
	}
	wg.Wait()

	var all []float64
	sumTotal, sumErr, sum := 0, 0, 0.0
	finish := end
	for i := range lat {
		all = append(all, lat[i]...)
		sumTotal += total[i]
		sumErr += errs[i]
		if *rate > 0 && last[i].After(finish) {
			finish = last[i] // a backlog at the end lowers the achieved rate
		}
	}
	if len(all) == 0 {
		log.Fatalf("no successful requests (%d errors)", sumErr)
	}
	sort.Float64s(all)
	for _, v := range all {
		sum += v
	}
	mean, squares := sum/float64(len(all)), 0.0
	for _, v := range all {
		squares += (v - mean) * (v - mean)
	}
	q := func(p float64) float64 { return all[min(len(all)-1, int(p*float64(len(all))))] }
	json.NewEncoder(os.Stdout).Encode(map[string]any{
		"rps":         float64(len(all)) / finish.Sub(recFrom).Seconds(),
		"requests":    sumTotal, // including warm-up: the divisor for CPU time
		"errors":      sumErr,
		"lat_mean_ms": mean,
		"lat_sd_ms":   math.Sqrt(squares / float64(len(all))),
		"lat_p50_ms":  q(.50), "lat_p90_ms": q(.90), "lat_p99_ms": q(.99),
		"lat_p999_ms": q(.999), "lat_max_ms": all[len(all)-1],
	})
}
