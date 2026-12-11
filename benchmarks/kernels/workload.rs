use std::collections::HashMap;

fn long_keys(width: usize, rounds: usize) -> u64 {
    let prefix = "x".repeat(width - 1);
    let keys: Vec<_> = (0..8).map(|i| format!("{prefix}{i}")).collect();
    let mut counts: HashMap<_, u64> = keys.iter().map(|k| (k.as_str(), 0)).collect();
    for _ in 0..rounds {
        for key in &keys {
            *counts.get_mut(key.as_str()).unwrap() += 1;
        }
    }
    counts.values().sum()
}

fn frequency(size: usize, rounds: usize) -> u64 {
    let words: Vec<_> = (0..size).map(|i| format!("word{}", i % 101)).collect();
    let mut counts = HashMap::<&str, u64>::new();
    for _ in 0..rounds {
        for word in &words {
            *counts.entry(word.as_str()).or_default() += 1;
        }
    }
    counts.values().map(|count| count * count).sum()
}

fn frequency_unique(size: usize, rounds: usize) -> u64 {
    let words: Vec<_> = (0..size).map(|i| format!("東京/{i}")).collect();
    let mut counts = HashMap::<&str, u64>::new();
    for step in 0..rounds {
        let delta = 1 + (step % 7) as u64;
        for word in &words {
            *counts.entry(word.as_str()).or_default() += delta;
        }
    }
    counts.values().map(|count| count * count).sum()
}

fn churn(size: usize, rounds: usize) -> u64 {
    let mut items: HashMap<_, _> = (0..size).map(|i| (i, i as u64)).collect();
    for i in 4..size {
        items.remove(&i);
    }
    for i in 0..rounds {
        let value = items.remove(&i).unwrap();
        items.insert(i + 4, value + 1);
    }
    items.values().sum()
}

fn indexed(size: usize, rounds: usize) -> u64 {
    let text = "aé漢🙂".repeat(size / 4);
    let chars: Vec<_> = text.chars().collect();
    let mut total = 0;
    for _ in 0..rounds {
        for i in 0..size {
            total += chars[i] as u64;
        }
    }
    total
}

fn iterated(size: usize, rounds: usize) -> u64 {
    let text = "aé漢🙂".repeat(size / 4);
    let mut total = 0;
    for _ in 0..rounds {
        for c in text.chars() {
            total += c as u64;
        }
    }
    total
}

fn count(size: usize, rounds: usize) -> u64 {
    let text = "xé漢🙂".repeat(size / 4);
    let mut total = 0;
    for _ in 0..rounds {
        total += text.chars().filter(|&c| c == 'x').count() as u64;
    }
    total
}

fn masked(seed: usize, rounds: usize) -> u64 {
    let mut state = seed as u32;
    for _ in 0..rounds {
        state = state.wrapping_mul(1664525).wrapping_add(1013904223);
    }
    state as u64
}

fn masked_xor(seed: usize, rounds: usize) -> u64 {
    let mut state = seed as u64;
    for _ in 0..rounds {
        let factor = state.wrapping_mul(4).wrapping_add(1);
        state = (state.wrapping_mul(factor).wrapping_add(1) ^ 0x5A5A5A58) & 0xFFFFFFFFFFFF;
    }
    state
}

fn main() {
    let mut args = std::env::args().skip(1);
    let name = args.next().unwrap();
    let size = args.next().unwrap().parse().unwrap();
    let rounds = args.next().unwrap().parse().unwrap();
    let result = match name.as_str() {
        "long_keys" => long_keys(size, rounds),
        "frequency" => frequency(size, rounds),
        "frequency_unique" => frequency_unique(size, rounds),
        "churn" => churn(size, rounds),
        "indexed" | "indexed_len" => indexed(size, rounds),
        "iterated" => iterated(size, rounds),
        "count_indexed" | "count_iterated" => count(size, rounds),
        "masked" | "masked_commuted" => masked(size, rounds),
        "masked_xor" => masked_xor(size, rounds),
        "startup" => 0,
        _ => panic!("unknown workload {name}"),
    };
    println!("{result}");
}
