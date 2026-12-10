import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Random;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

/** Streams, sorting and string building: deep JIT-compiled call stacks. */
public class App {
    static String work(long seed) {
        return new Random(seed).ints(2000).boxed().sorted()
                .filter(x -> (x & 1) == 0).map(x -> Integer.toString(x))
                .collect(Collectors.joining(",", "[", "]"));
    }

    public static void main(String[] args) throws Exception {
        HttpServer s = HttpServer.create(new InetSocketAddress(8080), 1024);
        s.createContext("/", ex -> {
            byte[] out = ex.getRequestURI().getPath().equals("/work")
                    ? work(ex.getRequestURI().hashCode()).getBytes(StandardCharsets.UTF_8)
                    : "ok\n".getBytes();
            ex.getRequestBody().readAllBytes();
            ex.sendResponseHeaders(200, out.length);
            try (var os = ex.getResponseBody()) { os.write(out); }
        });
        s.setExecutor(Executors.newFixedThreadPool(8));
        s.start();
    }
}
