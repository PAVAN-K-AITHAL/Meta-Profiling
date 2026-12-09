CC     ?= gcc
CFLAGS ?= -O2 -g -fno-omit-frame-pointer -Wall -Wextra

mpwl: mpwl.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f mpwl

.PHONY: clean
