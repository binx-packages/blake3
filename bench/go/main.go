// The same work as bench.bx with the two Go packages for BLAKE3. `luke` is
// lukechampine.com/blake3 and `zeebo` is github.com/zeebo/blake3:
//
//	bench-go luke|zeebo FILE
package main

import (
	"encoding/binary"
	"fmt"
	"hash"
	"io"
	"os"
	"sort"
	"time"

	zeebo "github.com/zeebo/blake3"
	luke "lukechampine.com/blake3"
)

func noise(n int) []byte {
	out := make([]byte, n)
	x := uint64(2026)
	for i := range out {
		x = x*6364136223846793005 + 1442695040888963407
		out[i] = byte(x >> 56)
	}
	return out
}

func first(b []byte) uint32 { return binary.LittleEndian.Uint32(b) }

// The middle one of five turns of 40 ms or more.
func measure(name string, f func() uint32) {
	calls := 1
	for ; ; calls *= 2 {
		t := time.Now()
		for i := 0; i < calls; i++ {
			f()
		}
		if time.Since(t) >= 40*time.Millisecond {
			break
		}
	}
	var times []float64
	var answer uint32
	for turn := 0; turn < 5; turn++ {
		t := time.Now()
		for i := 0; i < calls; i++ {
			answer = f()
		}
		times = append(times, float64(time.Since(t).Nanoseconds())/float64(calls))
	}
	sort.Float64s(times)
	fmt.Printf("%s %.2f %d\n", name, times[2], answer)
}

type way struct {
	sum    func([]byte) [32]byte
	fresh  func() hash.Hash
	keyed  func([]byte) hash.Hash
	output func(message, out []byte)
}

func main() {
	ways := map[string]way{
		"luke": {
			sum:   luke.Sum256,
			fresh: func() hash.Hash { return luke.New(32, nil) },
			keyed: func(key []byte) hash.Hash { return luke.New(32, key) },
			output: func(message, out []byte) {
				h := luke.New(32, nil)
				h.Write(message)
				io.ReadFull(h.XOF(), out)
			},
		},
		"zeebo": {
			sum:   zeebo.Sum256,
			fresh: func() hash.Hash { return zeebo.New() },
			keyed: func(key []byte) hash.Hash {
				h, err := zeebo.NewKeyed(key)
				if err != nil {
					panic(err)
				}
				return h
			},
			output: func(message, out []byte) {
				h := zeebo.New()
				h.Write(message)
				io.ReadFull(h.Digest(), out)
			},
		},
	}
	w, known := ways[os.Args[1]]
	if !known {
		panic("luke or zeebo")
	}
	all := noise(16777216)

	for _, size := range []int{64, 1024, 65536} {
		data := all[4096 : 4096+size]
		measure(fmt.Sprintf("hash-%d", size), func() uint32 {
			sum := w.sum(data)
			return first(sum[:])
		})
	}
	message := all[4096:4160]
	measure("keyed-64", func() uint32 {
		h := w.keyed(all[:32])
		h.Write(message)
		return first(h.Sum(nil))
	})
	measure("pieces-1048500", func() uint32 {
		h := w.fresh()
		for i := 0; i < 10485; i++ {
			h.Write(all[i*100 : i*100+100])
		}
		return first(h.Sum(nil))
	})
	out := make([]byte, 1048576)
	measure("output-1048576", func() uint32 {
		w.output(message, out)
		return first(out[1048572:])
	})

	// zeebo uses one core, and luke as many as Go has.
	cores := "one"
	if os.Args[1] == "luke" {
		cores = "all"
	}
	measure("hash-16777216-"+cores, func() uint32 {
		sum := w.sum(all)
		return first(sum[:])
	})
	buffer := make([]byte, 1048576)
	measure("file-536870912-"+cores, func() uint32 {
		f, err := os.Open(os.Args[2])
		if err != nil {
			panic(err)
		}
		defer f.Close()
		h := w.fresh()
		if _, err := io.CopyBuffer(struct{ io.Writer }{h}, struct{ io.Reader }{f}, buffer); err != nil {
			panic(err)
		}
		return first(h.Sum(nil))
	})
}
