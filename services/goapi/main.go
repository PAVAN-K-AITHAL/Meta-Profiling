// A small JSON API: hash work plus encoding, through net/http, so call stacks
// are as deep as in a typical Go service.
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
)

type item struct {
	ID   int    `json:"id"`
	Hash string `json:"hash"`
}

func compute(w http.ResponseWriter, r *http.Request) {
	items := make([]item, 200)
	seed := r.URL.Query().Get("k")
	for i := range items {
		h := sha256.Sum256([]byte(fmt.Sprintf("%s-%d", seed, i)))
		items[i] = item{i, hex.EncodeToString(h[:])}
	}
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(items)
}

func main() {
	http.HandleFunc("/healthz", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprintln(w, "ok") })
	http.HandleFunc("/compute", compute)
	log.Fatal(http.ListenAndServe(":8080", nil))
}
