# Frame pointers: perf -g unwinds through them. No sibling-call optimisation:
# every recursion level must stay on the stack.
CFLAGS = -O2 -Wall -fno-omit-frame-pointer -fno-optimize-sibling-calls

synth: synth.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f synth
.PHONY: clean
