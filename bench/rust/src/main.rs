//! The same work as bench.bx with the crate `blake3`: bench-rust FILE
//! "all" uses rayon, with every core.
use std::hint::black_box;
use std::time::Instant;

fn noise(n: usize) -> Vec<u8> {
    let mut x: u64 = 2026;
    (0..n)
        .map(|_| {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (x >> 56) as u8
        })
        .collect()
}

fn first(b: &[u8]) -> u32 {
    u32::from_le_bytes([b[0], b[1], b[2], b[3]])
}

/// The middle one of five turns of 40 ms or more.
fn measure(name: &str, mut f: impl FnMut() -> u32) {
    let mut calls = 1u32;
    loop {
        let t = Instant::now();
        for _ in 0..calls {
            black_box(f());
        }
        if t.elapsed().as_millis() >= 40 {
            break;
        }
        calls *= 2;
    }
    let mut answer = 0;
    let mut times: Vec<f64> = (0..5)
        .map(|_| {
            let t = Instant::now();
            for _ in 0..calls {
                answer = black_box(f());
            }
            t.elapsed().as_nanos() as f64 / calls as f64
        })
        .collect();
    times.sort_by(f64::total_cmp);
    println!("{name} {:.2} {answer}", times[2]);
}

fn main() {
    let path = std::env::args().nth(1).expect("the file to hash");
    let all = noise(16_777_216);

    for size in [64, 1024, 65_536] {
        let data = &all[4096..4096 + size];
        measure(&format!("hash-{size}"), || first(blake3::hash(black_box(data)).as_bytes()));
    }
    let key: [u8; 32] = all[..32].try_into().unwrap();
    let message = &all[4096..4160];
    measure("keyed-64", || first(blake3::keyed_hash(&key, black_box(message)).as_bytes()));
    measure("pieces-1048500", || {
        let mut h = blake3::Hasher::new();
        for i in 0..10_485 {
            h.update(&all[i * 100..i * 100 + 100]);
        }
        first(h.finalize().as_bytes())
    });
    let mut out = vec![0u8; 1_048_576];
    measure("output-1048576", || {
        blake3::Hasher::new().update(message).finalize_xof().fill(&mut out);
        first(&out[1_048_572..])
    });

    measure("hash-16777216-one", || first(blake3::hash(&all).as_bytes()));
    measure("hash-16777216-all", || {
        first(blake3::Hasher::new().update_rayon(&all).finalize().as_bytes())
    });
    measure("file-536870912-one", || {
        let file = std::fs::File::open(&path).unwrap();
        first(blake3::Hasher::new().update_reader(file).unwrap().finalize().as_bytes())
    });
    measure("file-536870912-all", || {
        first(blake3::Hasher::new().update_mmap_rayon(&path).unwrap().finalize().as_bytes())
    });
}
