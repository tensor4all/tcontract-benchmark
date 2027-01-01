//! p419.1 gate probe for tcontract-rs v0.23.0 (before) vs main (after).
//!
//! Reuses the short_side_160 harness structure and CSV record format, extended
//! with side/round/batch/binary_sha256 columns for alternating BEFORE/AFTER
//! rounds. Every cell is verified against an independent naive f64/Complex64
//! reference before any timing row is emitted (driver runs --verify-only once
//! per side/cell/thread count, then passes the measured rel_err to the timing
//! invocations).

use std::hint::black_box;
use std::ops::{Add, Mul, Sub};
use std::path::Path;
use std::process::ExitCode;
use std::time::{Duration, Instant};

use num_complex::Complex64;
use strided_view::{StridedView, StridedViewMut};
use tcontract::api::{CSpec, DType, Labels, LayoutSpec, OperandSpec, Problem, Scalar};
use tcontract::{Plan, PlanConfig, Reason};
use tcontract_exec::{ArenaProvider, BatchPolicy, Exec, Pool};
use tcontract_kernel::Element;

const THREAD_ENV_VARS: [&str; 5] = [
    "RAYON_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "MKL_NUM_THREADS",
];

#[derive(Clone)]
struct Cell {
    id: String,
    kind: &'static str,
    workload: &'static str,
    m: usize,
    n: usize,
    k: usize,
    batch: usize,
    a_dims: Vec<usize>,
    b_dims: Vec<usize>,
    d_dims: Vec<usize>,
    a_strides: Vec<isize>,
    b_strides: Vec<isize>,
    d_strides: Vec<isize>,
    a_labels: Vec<i64>,
    b_labels: Vec<i64>,
    d_labels: Vec<i64>,
}

fn strides_col(dims: &[usize]) -> Vec<isize> {
    let mut s = Vec::with_capacity(dims.len());
    let mut acc = 1isize;
    for &d in dims {
        s.push(acc);
        acc *= d as isize;
    }
    s
}

fn strides_order(dims: &[usize], order: &[usize]) -> Vec<isize> {
    let mut s = vec![0isize; dims.len()];
    let mut acc = 1isize;
    for &ax in order {
        s[ax] = acc;
        acc *= dims[ax] as isize;
    }
    s
}

fn prod(dims: &[usize]) -> usize {
    dims.iter().product::<usize>().max(1)
}

fn cells() -> Vec<Cell> {
    let mut v = Vec::new();
    for n in [2usize, 16, 32, 64, 128, 512, 2048] {
        let dims = vec![n, n];
        let st = strides_col(&dims);
        v.push(Cell {
            id: format!("gemm_n{n}"),
            kind: "gemm",
            workload: "gemm",
            m: n,
            n,
            k: n,
            batch: 1,
            a_dims: dims.clone(),
            b_dims: dims.clone(),
            d_dims: dims,
            a_strides: st.clone(),
            b_strides: st.clone(),
            d_strides: st,
            a_labels: vec![0, 2],
            b_labels: vec![2, 1],
            d_labels: vec![0, 1],
        });
    }
    for (id, batch, n) in [
        ("batch_gemm_many_small", 4096usize, 16usize),
        ("batch_gemm_few_large", 4usize, 512usize),
    ] {
        let a_dims = vec![n, n, batch];
        let b_dims = vec![n, n, batch];
        let d_dims = vec![n, n, batch];
        let a_st = strides_col(&a_dims);
        let b_st = strides_col(&b_dims);
        let d_st = strides_col(&d_dims);
        v.push(Cell {
            id: id.to_string(),
            kind: "batch_gemm",
            workload: "batched_gemm",
            m: n,
            n,
            k: n,
            batch,
            a_dims,
            b_dims,
            d_dims,
            a_strides: a_st,
            b_strides: b_st,
            d_strides: d_st,
            a_labels: vec![0, 2, 3],
            b_labels: vec![2, 1, 3],
            d_labels: vec![0, 1, 3],
        });
    }
    // Unbatched inner product: rank-0 output, length 1,048,576.
    let i = 1_048_576usize;
    v.push(Cell {
        id: "inner_product".to_string(),
        kind: "inner_product",
        workload: "inner_product",
        m: 1,
        n: 1,
        k: i,
        batch: 1,
        a_dims: vec![i],
        b_dims: vec![i],
        d_dims: vec![],
        a_strides: vec![1],
        b_strides: vec![1],
        d_strides: vec![],
        a_labels: vec![0],
        b_labels: vec![0],
        d_labels: vec![],
    });
    // Batched inner product pi,pi->p: p=1024, i=1024 (batch axis contiguous).
    let p = 1024usize;
    let ii = 1024usize;
    v.push(Cell {
        id: "batched_inner_product".to_string(),
        kind: "batched_inner_product",
        workload: "batched_inner_product",
        m: 1,
        n: 1,
        k: ii,
        batch: p,
        a_dims: vec![p, ii],
        b_dims: vec![p, ii],
        d_dims: vec![p],
        a_strides: vec![1, p as isize],
        b_strides: vec![1, p as isize],
        d_strides: vec![1],
        a_labels: vec![0, 1],
        b_labels: vec![0, 1],
        d_labels: vec![0],
    });
    // General contractions with permuted axes (from the repository's contract corpus).
    let a_dims = vec![64usize, 32, 32];
    let b_dims = vec![32usize, 32, 64];
    let d_dims = vec![64usize, 64];
    let d_st = strides_col(&d_dims);
    for (id, a_order, b_order) in [
        ("permuted_fusable", vec![2usize, 1, 0], vec![2usize, 0, 1]),
        ("permuted_nonfusable", vec![1usize, 0, 2], vec![1usize, 0, 2]),
    ] {
        v.push(Cell {
            id: id.to_string(),
            kind: "general",
            workload: "general_permuted",
            m: 64,
            n: 64,
            k: 1024,
            batch: 1,
            a_dims: a_dims.clone(),
            b_dims: b_dims.clone(),
            d_dims: d_dims.clone(),
            a_strides: strides_order(&a_dims, &a_order),
            b_strides: strides_order(&b_dims, &b_order),
            d_strides: d_st.clone(),
            a_labels: vec![0, 1, 2],
            b_labels: vec![2, 1, 3],
            d_labels: vec![0, 3],
        });
    }
    let dims4 = vec![16usize, 16, 16, 16];
    let st4 = strides_col(&dims4);
    v.push(Cell {
        id: "network_ijkl_klmn".to_string(),
        kind: "general",
        workload: "general_permuted",
        m: 256,
        n: 256,
        k: 256,
        batch: 1,
        a_dims: dims4.clone(),
        b_dims: dims4.clone(),
        d_dims: dims4,
        a_strides: st4.clone(),
        b_strides: st4.clone(),
        d_strides: st4,
        a_labels: vec![0, 1, 2, 3],
        b_labels: vec![2, 3, 4, 5],
        d_labels: vec![0, 1, 4, 5],
    });
    // New in tcontract 0.24.0 (#299, #310, #312, #314): GEMV and rank-1
    // outer-product cells. Shapes mirror the ZQCBench instances named in the
    // #299 worklog/tests, scaled so the guarded fast paths are reachable.
    // GEMV AXPY-like: P, rPuv -> ruv (coulomb.matrix layout; output r,u).
    v.push(Cell {
        id: "gemv_axpy".to_string(),
        kind: "general_labels",
        workload: "gemv",
        m: 67 * 4,
        n: 1,
        k: 64,
        batch: 1,
        a_dims: vec![64],
        b_dims: vec![67, 64, 4],
        d_dims: vec![67, 4],
        a_strides: vec![1],
        b_strides: vec![1, 67, 67 * 64],
        d_strides: vec![1, 67],
        a_labels: vec![0],
        b_labels: vec![1, 0, 2],
        d_labels: vec![1, 2],
    });
    // GEMV DOT-like: rPuv, rvu -> P (coulomb.aux_density layout).
    v.push(Cell {
        id: "gemv_dot".to_string(),
        kind: "general_labels",
        workload: "gemv",
        m: 256,
        n: 1,
        k: 512,
        batch: 1,
        a_dims: vec![32, 4, 256, 4],
        b_dims: vec![4, 32, 4],
        d_dims: vec![256],
        a_strides: vec![1, 32, 32 * 4, 32 * 4 * 256],
        b_strides: vec![1, 4, 4 * 32],
        d_strides: vec![1],
        a_labels: vec![1, 2, 0, 3],
        b_labels: vec![2, 1, 3],
        d_labels: vec![0],
    });
    // Unit-stride-H batch-inner GEMV: mf,Pmf -> fP (fae.cd_inner_v layout).
    v.push(Cell {
        id: "gemv_batched".to_string(),
        kind: "general_labels",
        workload: "gemv_batched",
        m: 1,
        n: 160,
        k: 160,
        batch: 37,
        a_dims: vec![37, 160],
        b_dims: vec![37, 160, 160],
        d_dims: vec![160, 37],
        a_strides: vec![1, 37],
        b_strides: vec![1, 37, 37 * 160],
        d_strides: vec![1, 160],
        a_labels: vec![0, 1],
        b_labels: vec![0, 1, 2],
        d_labels: vec![2, 0],
    });
    // Rank-1 outer products (k == 1): ie,ma -> imae (t2.ring_t1t1_outer
    // layout, non-fusable so the default plan takes the packed outer path).
    // outer_1m: 131072 outputs = 1 MiB f64 / 2 MiB c64.
    // outer_nt: 4194304 outputs = 32 MiB f64 / 64 MiB c64 (NT stores).
    for (id, i, e, m_, a) in [
        ("outer_1m", 16usize, 16usize, 32usize, 16usize),
        ("outer_nt", 32usize, 32usize, 64usize, 64usize),
    ] {
        v.push(Cell {
            id: id.to_string(),
            kind: "general_labels",
            workload: "outer",
            m: i * e,
            n: m_ * a,
            k: 1,
            batch: 1,
            a_dims: vec![i, e],
            b_dims: vec![m_, a],
            d_dims: vec![i, m_, a, e],
            a_strides: vec![1, i as isize],
            b_strides: vec![1, m_ as isize],
            d_strides: vec![1, i as isize, (i * m_) as isize, (i * m_ * a) as isize],
            a_labels: vec![0, 1],
            b_labels: vec![2, 3],
            d_labels: vec![0, 2, 3, 1],
        });
    }
    v
}

fn seed_for(id: &str) -> u64 {
    let mut s = 0xcbf29ce484222325u64;
    for b in id.bytes() {
        s ^= b as u64;
        s = s.wrapping_mul(0x100000001b3);
    }
    s | 1
}

#[derive(Clone, Debug)]
struct Opts {
    dtype: String,
    threads: usize,
    rev: String,
    side: String,
    round: u32,
    host: String,
    mhz: Option<u64>,
    nproc: usize,
    job_id: String,
    binary_sha256: String,
    verify_rel_err: Option<f64>,
    expected_cpus: Option<String>,
    observer_cpus: Option<String>,
    cell: Option<String>,
    warmup_ms: u64,
    warmup_calls: usize,
    samples: usize,
    verify_only: bool,
    route_only: bool,
    list: bool,
    header: bool,
}

fn parse_opts() -> Result<Opts, String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut dtype = None;
    let mut threads = None;
    let mut rev = None;
    let mut side = "before".to_string();
    let mut round = 0u32;
    let mut host = None;
    let mut mhz = None;
    let mut nproc = None;
    let mut job_id = None;
    let mut binary_sha256 = String::new();
    let mut verify_rel_err = None;
    let mut expected_cpus = None;
    let mut observer_cpus = None;
    let mut cell = None;
    let mut warmup_ms = 1500u64;
    let mut warmup_calls = 3usize;
    let mut samples = 5usize;
    let mut verify_only = false;
    let mut route_only = false;
    let mut list = false;
    let mut header = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--dtype" => {
                i += 1;
                dtype = args.get(i).cloned();
            }
            "--threads" => {
                i += 1;
                let v = args.get(i).ok_or("--threads requires a value")?;
                threads = Some(v.parse::<usize>().map_err(|_| format!("bad --threads {v}"))?);
            }
            "--rev" => {
                i += 1;
                rev = args.get(i).cloned();
            }
            "--side" => {
                i += 1;
                side = args.get(i).cloned().ok_or("--side requires a value")?;
            }
            "--round" => {
                i += 1;
                let v = args.get(i).ok_or("--round requires a value")?;
                round = v.parse::<u32>().map_err(|_| format!("bad --round {v}"))?;
            }
            "--host" => {
                i += 1;
                host = args.get(i).cloned();
            }
            "--mhz" => {
                i += 1;
                let v = args.get(i).ok_or("--mhz requires a value")?;
                mhz = Some(v.parse::<u64>().map_err(|_| format!("bad --mhz {v}"))?);
            }
            "--nproc" => {
                i += 1;
                let v = args.get(i).ok_or("--nproc requires a value")?;
                nproc = Some(v.parse::<usize>().map_err(|_| format!("bad --nproc {v}"))?);
            }
            "--job-id" => {
                i += 1;
                job_id = args.get(i).cloned();
            }
            "--binary-sha256" => {
                i += 1;
                binary_sha256 = args.get(i).cloned().unwrap_or_default();
            }
            "--verify-rel-err" => {
                i += 1;
                let v = args.get(i).ok_or("--verify-rel-err requires a value")?;
                verify_rel_err = Some(v.parse::<f64>().map_err(|_| format!("bad --verify-rel-err {v}"))?);
            }
            "--expected-cpus" => {
                i += 1;
                expected_cpus = args.get(i).cloned();
            }
            "--observer-cpus" => {
                i += 1;
                observer_cpus = args.get(i).cloned();
            }
            "--cell" => {
                i += 1;
                cell = args.get(i).cloned();
            }
            "--warmup-ms" => {
                i += 1;
                let v = args.get(i).ok_or("--warmup-ms requires a value")?;
                warmup_ms = v.parse::<u64>().map_err(|_| format!("bad --warmup-ms {v}"))?;
            }
            "--warmup" => {
                i += 1;
                let v = args.get(i).ok_or("--warmup requires a value")?;
                warmup_calls = v.parse::<usize>().map_err(|_| format!("bad --warmup {v}"))?;
            }
            "--samples" => {
                i += 1;
                let v = args.get(i).ok_or("--samples requires a value")?;
                samples = v.parse::<usize>().map_err(|_| format!("bad --samples {v}"))?;
            }
            "--verify-only" => verify_only = true,
            "--route-only" => route_only = true,
            "--list" => list = true,
            "--header" => header = true,
            other => return Err(format!("unknown argument: {other}")),
        }
        i += 1;
    }

    if list {
        return Ok(Opts {
            dtype: "f64".into(),
            threads: 1,
            rev: String::new(),
            side,
            round,
            host: String::new(),
            mhz: None,
            nproc: 1,
            job_id: String::new(),
            binary_sha256,
            verify_rel_err,
            expected_cpus,
            observer_cpus,
            cell,
            warmup_ms,
            warmup_calls,
            samples,
            verify_only,
            route_only,
            list,
            header,
        });
    }

    let dtype = dtype.ok_or("--dtype is required (f64|c64)")?;
    if !matches!(dtype.as_str(), "f64" | "c64") {
        return Err(format!("unsupported --dtype {dtype}"));
    }
    let threads = threads.ok_or("--threads is required")?;
    if threads == 0 {
        return Err("--threads must be >= 1".into());
    }
    let rev = rev.ok_or("--rev <40-hex> is required")?;
    if rev.len() != 40 || !rev.chars().all(|c| c.is_ascii_hexdigit()) {
        return Err(format!("--rev must be a full 40-hex commit SHA, got {rev:?}"));
    }
    let host = host.ok_or("--host is required")?;
    let nproc = nproc.ok_or("--nproc is required")?;
    let job_id = job_id.ok_or("--job-id is required")?;
    if samples == 0 {
        return Err("--samples must be >= 1".into());
    }
    if !verify_only {
        if expected_cpus.is_none() {
            return Err("--expected-cpus is required for timing runs".into());
        }
        if warmup_ms < 500 {
            return Err(format!("--warmup-ms must be >= 500, got {warmup_ms}"));
        }
        if !matches!(side.as_str(), "before" | "after") {
            return Err(format!("--side must be before|after, got {side:?}"));
        }
        if round == 0 {
            return Err("--round must be >= 1 for timing runs".into());
        }
        if binary_sha256.is_empty() {
            return Err("--binary-sha256 is required for timing runs".into());
        }
        if verify_rel_err.is_none() {
            return Err("--verify-rel-err is required for timing runs".into());
        }
    }

    Ok(Opts {
        dtype,
        threads,
        rev,
        side,
        round,
        host,
        mhz,
        nproc,
        job_id,
        binary_sha256,
        verify_rel_err,
        expected_cpus,
        observer_cpus,
        cell,
        warmup_ms,
        warmup_calls,
        samples,
        verify_only,
        route_only,
        list,
        header,
    })
}

fn parse_cpu_list(spec: &str) -> Result<Vec<usize>, String> {
    let trimmed = spec.trim();
    if trimmed.is_empty() {
        return Err("empty CPU list".into());
    }
    let mut out = Vec::new();
    for part in trimmed.split(',') {
        let p = part.trim();
        if p.is_empty() {
            return Err(format!("invalid empty element in CPU list {spec:?}"));
        }
        if let Some((a, b)) = p.split_once('-') {
            let lo: usize = a.trim().parse().map_err(|_| format!("invalid CPU range start in {spec:?}"))?;
            let hi: usize = b.trim().parse().map_err(|_| format!("invalid CPU range end in {spec:?}"))?;
            if lo > hi {
                return Err(format!("descending CPU range {lo}-{hi} in {spec:?}"));
            }
            out.extend(lo..=hi);
        } else {
            let cpu: usize = p.parse().map_err(|_| format!("invalid CPU id {p:?} in {spec:?}"))?;
            out.push(cpu);
        }
    }
    out.sort_unstable();
    out.dedup();
    if out.is_empty() {
        return Err(format!("empty parsed CPU list from {spec:?}"));
    }
    Ok(out)
}

fn read_cpus_allowed_list(status_path: &Path) -> Result<Vec<usize>, String> {
    let text = std::fs::read_to_string(status_path)
        .map_err(|e| format!("cannot read {}: {e}", status_path.display()))?;
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("Cpus_allowed_list:") {
            return parse_cpu_list(rest);
        }
    }
    Err(format!("missing Cpus_allowed_list in {}", status_path.display()))
}

fn verify_effective_affinity(
    expected_spec: &str,
    observer_spec: Option<&str>,
    requested_threads: usize,
    allow_worker_subset: bool,
) -> Result<usize, String> {
    let expected = parse_cpu_list(expected_spec)?;
    if expected.len() != requested_threads {
        return Err(format!(
            "expected CPU set {expected:?} has {} CPUs, != --threads {requested_threads}",
            expected.len()
        ));
    }
    if let Some(obs_spec) = observer_spec {
        let observer = parse_cpu_list(obs_spec)?;
        if let Some(&overlap) = expected.iter().find(|c| observer.contains(c)) {
            return Err(format!(
                "measured CPU set {expected:?} overlaps observer CPU set {observer:?} at cpu {overlap}"
            ));
        }
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = allow_worker_subset;
        return Err("effective CPU affinity verification requires Linux /proc".into());
    }
    #[cfg(target_os = "linux")]
    {
        let self_allowed = read_cpus_allowed_list(Path::new("/proc/self/status"))?;
        if self_allowed != expected {
            return Err(format!(
                "effective process affinity {self_allowed:?} != expected {expected:?} (possible Slurm cpuset intersection)"
            ));
        }
        let mut checked_threads = 0usize;
        let mut union_cpus: Vec<usize> = Vec::new();
        let task_dir = std::fs::read_dir("/proc/self/task")
            .map_err(|e| format!("cannot read /proc/self/task: {e}"))?;
        for entry in task_dir {
            let entry = entry.map_err(|e| format!("reading /proc/self/task entry: {e}"))?;
            let status_path = entry.path().join("status");
            let tid_allowed = read_cpus_allowed_list(&status_path)?;
            if allow_worker_subset {
                if tid_allowed.is_empty() || !tid_allowed.iter().all(|c| expected.contains(c)) {
                    return Err(format!(
                        "thread {} effective affinity {tid_allowed:?} is not a non-empty subset of expected {expected:?}",
                        entry.file_name().to_string_lossy()
                    ));
                }
            } else if tid_allowed != expected {
                return Err(format!(
                    "thread {} effective affinity {tid_allowed:?} != expected {expected:?}",
                    entry.file_name().to_string_lossy()
                ));
            }
            union_cpus.extend(tid_allowed);
            checked_threads += 1;
        }
        if checked_threads == 0 {
            return Err("no OS threads found under /proc/self/task".into());
        }
        if allow_worker_subset && requested_threads > 1 && checked_threads < requested_threads {
            return Err(format!(
                "only {checked_threads} OS threads found under /proc/self/task, expected >= {requested_threads}"
            ));
        }
        union_cpus.sort_unstable();
        union_cpus.dedup();
        if union_cpus != expected {
            return Err(format!(
                "union of thread affinities {union_cpus:?} != expected {expected:?}"
            ));
        }
        Ok(checked_threads)
    }
}

fn read_live_mhz(fallback: Option<u64>) -> u64 {
    let p = Path::new("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq");
    if let Ok(text) = std::fs::read_to_string(p) {
        if let Ok(khz) = text.trim().parse::<u64>() {
            if khz > 0 {
                return (khz + 500) / 1000;
            }
        }
    }
    fallback.unwrap_or(0)
}

fn check_thread_env(requested: usize) -> Result<(), String> {
    for var in THREAD_ENV_VARS {
        if let Ok(val) = std::env::var(var) {
            let v = val.trim();
            if !v.is_empty() && v != requested.to_string() && v != "1" {
                return Err(format!("{var}={val} conflicts with --threads {requested}"));
            }
        }
    }
    Ok(())
}

trait ProbeScalar:
    Scalar
    + Copy
    + Add<Output = Self>
    + Mul<Output = Self>
    + Sub<Output = Self>
    + PartialEq
    + std::fmt::Debug
{
    const DTYPE: DType;
    const NAME: &'static str;
    const FLOPS_PER_FMA: f64;
    fn make_vec(len: usize, seed: u64) -> Vec<Self>;
    fn norm_sqr(self) -> f64;
    fn is_finite_val(self) -> bool;
}

fn next_unit(state: &mut u64) -> f64 {
    *state = state
        .wrapping_mul(6364136223846793005)
        .wrapping_add(1442695040888963407);
    ((*state >> 11) as f64) / ((1u64 << 53) as f64) - 0.5
}

impl ProbeScalar for f64 {
    const DTYPE: DType = DType::F64;
    const NAME: &'static str = "f64";
    const FLOPS_PER_FMA: f64 = 2.0;
    fn make_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut s = seed;
        (0..len).map(|_| 2.0 * next_unit(&mut s)).collect()
    }
    fn norm_sqr(self) -> f64 {
        self * self
    }
    fn is_finite_val(self) -> bool {
        self.is_finite()
    }
}

impl ProbeScalar for Complex64 {
    const DTYPE: DType = DType::C64;
    const NAME: &'static str = "c64";
    const FLOPS_PER_FMA: f64 = 8.0;
    fn make_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut s = seed;
        (0..len)
            .map(|_| Complex64::new(2.0 * next_unit(&mut s), 2.0 * next_unit(&mut s)))
            .collect()
    }
    fn norm_sqr(self) -> f64 {
        self.re * self.re + self.im * self.im
    }
    fn is_finite_val(self) -> bool {
        self.re.is_finite() && self.im.is_finite()
    }
}

fn spec(dims: &[usize], strides: &[isize]) -> OperandSpec {
    OperandSpec::new(LayoutSpec::new(dims, strides, 0).expect("a valid layout"))
}

fn build_problem(cell: &Cell, dtype: DType) -> Result<Problem, String> {
    let a = spec(&cell.a_dims, &cell.a_strides);
    let b = spec(&cell.b_dims, &cell.b_strides);
    let d = spec(&cell.d_dims, &cell.d_strides);
    let labels = Labels::new(&cell.a_labels, &cell.b_labels, &cell.d_labels);
    Problem::from_labels(dtype, a, b, CSpec::Absent, d, &labels)
        .map_err(|e| format!("{}: Problem::from_labels failed: {e}", cell.id))
}

fn ref_gemm<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    let (m, n, k) = (cell.m, cell.n, cell.k);
    let mut d = vec![<T as Element>::zero(); m * n];
    for j in 0..n {
        let bcol = &b[j * k..(j + 1) * k];
        let dcol = &mut d[j * m..(j + 1) * m];
        for p in 0..k {
            let bv = bcol[p];
            let acol = &a[p * m..(p + 1) * m];
            for i in 0..m {
                dcol[i] = dcol[i] + acol[i] * bv;
            }
        }
    }
    d
}

fn ref_batch_gemm<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    let (m, n, k, batch) = (cell.m, cell.n, cell.k, cell.batch);
    let mut d = vec![<T as Element>::zero(); m * n * batch];
    for bb in 0..batch {
        let a_off = bb * m * k;
        let b_off = bb * k * n;
        let d_off = bb * m * n;
        for j in 0..n {
            let bcol = &b[b_off + j * k..b_off + (j + 1) * k];
            let dcol = &mut d[d_off + j * m..d_off + (j + 1) * m];
            for p in 0..k {
                let bv = bcol[p];
                let acol = &a[a_off + p * m..a_off + (p + 1) * m];
                for i in 0..m {
                    dcol[i] = dcol[i] + acol[i] * bv;
                }
            }
        }
    }
    d
}

fn ref_inner<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    let mut acc = <T as Element>::zero();
    for i in 0..cell.k {
        acc = acc + a[i] * b[i];
    }
    vec![acc]
}

fn ref_batched_inner<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    let (p, i) = (cell.batch, cell.k);
    let mut d = vec![<T as Element>::zero(); p];
    for item in 0..p {
        let mut acc = <T as Element>::zero();
        for t in 0..i {
            let idx = item + t * p;
            acc = acc + a[idx] * b[idx];
        }
        d[item] = acc;
    }
    d
}

fn ref_general<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    if cell.id.starts_with("permuted") {
        let (aa, bb, cc, dd) = (64usize, 32usize, 32usize, 64usize);
        let mut d = vec![<T as Element>::zero(); aa * dd];
        for dd_i in 0..dd {
            for aa_i in 0..aa {
                let mut acc = <T as Element>::zero();
                for q in 0..cc {
                    for p in 0..bb {
                        let a_off = aa_i as isize * cell.a_strides[0]
                            + p as isize * cell.a_strides[1]
                            + q as isize * cell.a_strides[2];
                        let b_off = q as isize * cell.b_strides[0]
                            + p as isize * cell.b_strides[1]
                            + dd_i as isize * cell.b_strides[2];
                        acc = acc + a[a_off as usize] * b[b_off as usize];
                    }
                }
                let d_off = aa_i as isize * cell.d_strides[0] + dd_i as isize * cell.d_strides[1];
                d[d_off as usize] = acc;
            }
        }
        d
    } else {
        // network_ijkl_klmn: A[i,j,k,l], B[k,l,m,n], D[i,j,m,n], all 16^4.
        let e = 16usize;
        let mut d = vec![<T as Element>::zero(); e * e * e * e];
        for n_ in 0..e {
            for m_ in 0..e {
                for j in 0..e {
                    for i in 0..e {
                        let mut acc = <T as Element>::zero();
                        for l in 0..e {
                            for k in 0..e {
                                let a_off = i as isize * cell.a_strides[0]
                                    + j as isize * cell.a_strides[1]
                                    + k as isize * cell.a_strides[2]
                                    + l as isize * cell.a_strides[3];
                                let b_off = k as isize * cell.b_strides[0]
                                    + l as isize * cell.b_strides[1]
                                    + m_ as isize * cell.b_strides[2]
                                    + n_ as isize * cell.b_strides[3];
                                acc = acc + a[a_off as usize] * b[b_off as usize];
                            }
                        }
                        let d_off = i as isize * cell.d_strides[0]
                            + j as isize * cell.d_strides[1]
                            + m_ as isize * cell.d_strides[2]
                            + n_ as isize * cell.d_strides[3];
                        d[d_off as usize] = acc;
                    }
                }
            }
        }
        d
    }
}

fn ref_general_labels<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    // Label-driven naive reference for any contraction with unique labels per
    // operand: free labels come from D, contracted labels are the rest.
    let out_len = prod(&cell.d_dims);
    let mut d = vec![<T as Element>::zero(); out_len];
    let mut extents: Vec<(i64, usize)> = Vec::new();
    let mut add_extent = |lbl: i64, ext: usize| {
        if let Some(e) = extents.iter_mut().find(|(l, _)| *l == lbl) {
            debug_assert_eq!(e.1, ext);
        } else {
            extents.push((lbl, ext));
        }
    };
    for ax in 0..cell.a_dims.len() {
        add_extent(cell.a_labels[ax], cell.a_dims[ax]);
    }
    for ax in 0..cell.b_dims.len() {
        add_extent(cell.b_labels[ax], cell.b_dims[ax]);
    }
    for ax in 0..cell.d_dims.len() {
        add_extent(cell.d_labels[ax], cell.d_dims[ax]);
    }
    let a_lookup = |lbl: i64| -> Option<isize> {
        cell.a_labels
            .iter()
            .position(|&l| l == lbl)
            .map(|ax| cell.a_strides[ax])
    };
    let b_lookup = |lbl: i64| -> Option<isize> {
        cell.b_labels
            .iter()
            .position(|&l| l == lbl)
            .map(|ax| cell.b_strides[ax])
    };
    let mut contracted: Vec<(i64, usize)> = Vec::new();
    for &(lbl, ext) in &extents {
        if !cell.d_labels.contains(&lbl) {
            contracted.push((lbl, ext));
        }
    }
    let rank = cell.d_dims.len();
    let crank = contracted.len();
    let mut coords = vec![0usize; rank];
    loop {
        let mut a_base = 0isize;
        let mut b_base = 0isize;
        let mut d_off = 0isize;
        for ax in 0..rank {
            let c = coords[ax] as isize;
            let lbl = cell.d_labels[ax];
            d_off += c * cell.d_strides[ax];
            if let Some(st) = a_lookup(lbl) {
                a_base += c * st;
            }
            if let Some(st) = b_lookup(lbl) {
                b_base += c * st;
            }
        }
        let mut acc = <T as Element>::zero();
        let mut cc = vec![0usize; crank];
        loop {
            let mut ao = a_base;
            let mut bo = b_base;
            for i in 0..crank {
                let c = cc[i] as isize;
                let lbl = contracted[i].0;
                if let Some(st) = a_lookup(lbl) {
                    ao += c * st;
                }
                if let Some(st) = b_lookup(lbl) {
                    bo += c * st;
                }
            }
            acc = acc + a[ao as usize] * b[bo as usize];
            let mut k = 0usize;
            while k < crank {
                cc[k] += 1;
                if cc[k] < contracted[k].1 {
                    break;
                }
                cc[k] = 0;
                k += 1;
            }
            if k >= crank {
                break;
            }
        }
        d[d_off as usize] = acc;
        let mut k = 0usize;
        while k < rank {
            coords[k] += 1;
            if coords[k] < cell.d_dims[k] {
                break;
            }
            coords[k] = 0;
            k += 1;
        }
        if k >= rank {
            break;
        }
    }
    d
}

fn reference<T: ProbeScalar>(cell: &Cell, a: &[T], b: &[T]) -> Vec<T> {
    match cell.kind {
        "gemm" => ref_gemm(cell, a, b),
        "batch_gemm" => ref_batch_gemm(cell, a, b),
        "inner_product" => ref_inner(cell, a, b),
        "batched_inner_product" => ref_batched_inner(cell, a, b),
        "general" => ref_general(cell, a, b),
        "general_labels" => ref_general_labels(cell, a, b),
        _ => unreachable!(),
    }
}

fn rel_error<T: ProbeScalar>(got: &[T], want: &[T]) -> Result<f64, String> {
    if got.len() != want.len() {
        return Err(format!("length mismatch: {} vs {}", got.len(), want.len()));
    }
    let mut err2 = 0.0f64;
    let mut ref2 = 0.0f64;
    for (&g, &w) in got.iter().zip(want.iter()) {
        if !g.is_finite_val() {
            return Err(format!("non-finite output element: {g:?}"));
        }
        let diff = g - w;
        err2 += diff.norm_sqr();
        ref2 += w.norm_sqr();
    }
    let rel = (err2 / ref2.max(1e-300)).sqrt();
    if !rel.is_finite() {
        return Err(format!("non-finite relative error {rel}"));
    }
    Ok(rel)
}

fn reason_label(reason: Reason) -> String {
    match reason {
        Reason::Forced => "forced".to_string(),
        Reason::AllBatch => "all_batch".to_string(),
        Reason::Fused => "fused".to_string(),
        Reason::AboveFaerLimit { volume, limit } => format!("above_faer_limit({volume}>{limit})"),
        Reason::NotFusable => "not_fusable".to_string(),
        Reason::InnerProduct => "inner_product".to_string(),
        Reason::RankK => "rank_k".to_string(),
        other => format!("{other:?}"),
    }
}

const HEADER: &str = "rev,side,round,host,mhz,nproc,threads,job_id,dtype,workload,case,m,n,k,batch,volume,arm,route_algorithm,route_reason,packed_family,packed_mr_nr,packed_swapped,tuning_class,verify_status,verify_rel_err,samples,median_ns,min_ns,p25_ns,p75_ns,max_ns,iqr_pct,gflops,samples_ns,binary_sha256";

fn run_typed<T: ProbeScalar>(opts: &Opts, cell: &Cell, exec: &mut Exec<'_>) -> Result<(), String> {
    let problem = build_problem(cell, <T as ProbeScalar>::DTYPE)?;
    let plan = Plan::<T>::new(&problem, &PlanConfig::default())
        .map_err(|e| format!("{}: Plan::new failed: {e}", cell.id))?;
    if opts.route_only {
        let report = plan.report();
        println!(
            "ROUTE,{},{},{},{},{}",
            cell.id,
            <T as ProbeScalar>::NAME,
            opts.threads,
            report.algorithm.name(),
            reason_label(report.reason)
        );
        return Ok(());
    }
    let seed = seed_for(&cell.id);
    let a = T::make_vec(prod(&cell.a_dims), seed ^ 0x1111_2222);
    let b = T::make_vec(prod(&cell.b_dims), seed ^ 0x3333_4444);
    let mut d = vec![<T as Element>::zero(); prod(&cell.d_dims)];
    let av = StridedView::<T>::new(&a, &cell.a_dims, &cell.a_strides, 0)
        .map_err(|e| format!("{}: view A: {e}", cell.id))?;
    let bv = StridedView::<T>::new(&b, &cell.b_dims, &cell.b_strides, 0)
        .map_err(|e| format!("{}: view B: {e}", cell.id))?;
    let one = <T as Element>::one();

    if opts.verify_only {
        {
            let mut dv = StridedViewMut::new(&mut d, &cell.d_dims, &cell.d_strides, 0)
                .map_err(|e| format!("{}: view D: {e}", cell.id))?;
            plan.execute_into(exec, one, &av, &bv, &mut dv)
                .map_err(|e| format!("{}: verify execute failed: {e}", cell.id))?;
        }
        let want = reference(cell, &a, &b);
        let rel = rel_error(&d, &want)
            .map_err(|e| format!("{} {}T verify failed: {e}", cell.id, opts.threads))?;
        if rel > 1e-10 {
            return Err(format!(
                "{} {}T verify failed: rel_err={rel:.3e} exceeds 1e-10",
                cell.id, opts.threads
            ));
        }
        println!(
            "VERIFY,{},{},{},ok,{:.6e}",
            cell.id, <T as ProbeScalar>::NAME, opts.threads, rel
        );
        return Ok(());
    }

    let rel_err = opts.verify_rel_err.unwrap();
    let report = plan.report();
    let algo = report.algorithm.name();
    let reason = reason_label(report.reason);
    let (family, mr_nr, swapped, tclass) = match &report.packed {
        Some(p) => (
            p.family_id.to_string(),
            format!("{}x{}", p.mr, p.nr),
            p.swapped.to_string(),
            format!("{:?}", p.tuning_class),
        ),
        None => (
            "none".to_string(),
            "none".to_string(),
            "none".to_string(),
            "none".to_string(),
        ),
    };

    let mut dv = StridedViewMut::new(&mut d, &cell.d_dims, &cell.d_strides, 0)
        .map_err(|e| format!("{}: view D: {e}", cell.id))?;
    let prime = Duration::from_millis(opts.warmup_ms);
    let mhz_before = read_live_mhz(opts.mhz);
    let start = Instant::now();
    while start.elapsed() < prime {
        plan.execute_into(exec, one, black_box(&av), black_box(&bv), &mut dv)
            .map_err(|e| format!("{}: prime execute failed: {e}", cell.id))?;
    }
    for _ in 0..opts.warmup_calls {
        plan.execute_into(exec, one, black_box(&av), black_box(&bv), &mut dv)
            .map_err(|e| format!("{}: warmup execute failed: {e}", cell.id))?;
    }

    // Calibrate a per-sample iteration count targeting ~2 ms per sample window.
    let cal_start = Instant::now();
    let mut count = 0u64;
    while cal_start.elapsed() < Duration::from_millis(5) {
        plan.execute_into(exec, one, black_box(&av), black_box(&bv), &mut dv)
            .map_err(|e| format!("{}: calibration execute failed: {e}", cell.id))?;
        count += 1;
        if count >= 2_000_000 {
            break;
        }
    }
    let cal_ns = cal_start.elapsed().as_secs_f64() * 1e9;
    let est_ns = (cal_ns / count.max(1) as f64).max(1.0);
    let iters = ((2_000_000.0 / est_ns).round() as usize).clamp(1, 2_000_000);

    let mut samples = Vec::with_capacity(opts.samples);
    for _ in 0..opts.samples {
        let t0 = Instant::now();
        for _ in 0..iters {
            plan.execute_into(exec, one, black_box(&av), black_box(&bv), &mut dv)
                .map_err(|e| format!("{}: timed execute failed: {e}", cell.id))?;
        }
        let ns = t0.elapsed().as_nanos() as f64 / iters as f64;
        samples.push(ns);
    }
    let mhz_after = read_live_mhz(opts.mhz);
    let mhz = if mhz_before > 0 && mhz_after > 0 {
        (mhz_before + mhz_after) / 2
    } else {
        mhz_before.max(mhz_after).max(opts.mhz.unwrap_or(0))
    };
    samples.sort_by(f64::total_cmp);
    let q = |k: usize| samples[(samples.len() - 1) * k / 4];
    let median = samples[samples.len() / 2];
    let min_ns = q(0);
    let p25 = q(1);
    let p75 = q(3);
    let max_ns = q(4);
    let iqr_pct = if median > 0.0 {
        100.0 * (p75 - p25) / median
    } else {
        0.0
    };
    let volume = (cell.m as u64)
        .saturating_mul(cell.n as u64)
        .saturating_mul(cell.k as u64)
        .saturating_mul(cell.batch as u64);
    let gflops = if median > 0.0 {
        <T as ProbeScalar>::FLOPS_PER_FMA * volume as f64 / median
    } else {
        0.0
    };
    let samples_str: String = samples
        .iter()
        .map(|x| format!("{x:.0}"))
        .collect::<Vec<_>>()
        .join(";");
    if opts.header {
        println!("{HEADER}");
    }
    let row = vec![
        opts.rev.clone(),
        opts.side.clone(),
        opts.round.to_string(),
        opts.host.clone(),
        mhz.to_string(),
        opts.nproc.to_string(),
        opts.threads.to_string(),
        opts.job_id.clone(),
        <T as ProbeScalar>::NAME.to_string(),
        cell.workload.to_string(),
        cell.id.clone(),
        cell.m.to_string(),
        cell.n.to_string(),
        cell.k.to_string(),
        cell.batch.to_string(),
        volume.to_string(),
        "plan".to_string(),
        algo.to_string(),
        reason,
        family,
        mr_nr,
        swapped,
        tclass,
        "ok".to_string(),
        format!("{rel_err:.6e}"),
        samples.len().to_string(),
        format!("{median:.2}"),
        format!("{min_ns:.2}"),
        format!("{p25:.2}"),
        format!("{p75:.2}"),
        format!("{max_ns:.2}"),
        format!("{iqr_pct:.2}"),
        format!("{gflops:.3}"),
        samples_str,
        opts.binary_sha256.clone(),
    ];
    println!("{}", row.join(","));
    Ok(())
}

fn dispatch(opts: &Opts, cell: &Cell, exec: &mut Exec<'_>) -> Result<(), String> {
    match opts.dtype.as_str() {
        "f64" => run_typed::<f64>(opts, cell, exec),
        "c64" => run_typed::<Complex64>(opts, cell, exec),
        other => Err(format!("unsupported dtype {other}")),
    }
}

fn main() -> ExitCode {
    let opts = match parse_opts() {
        Ok(o) => o,
        Err(e) => {
            eprintln!("error: {e}");
            return ExitCode::from(2);
        }
    };
    let all_cells = cells();
    if opts.list {
        for c in &all_cells {
            println!("{}", c.id);
        }
        return ExitCode::SUCCESS;
    }
    let cell = match &opts.cell {
        Some(id) => match all_cells.iter().find(|c| &c.id == id) {
            Some(c) => c.clone(),
            None => {
                eprintln!("error: unknown cell {id:?}");
                return ExitCode::from(2);
            }
        },
        None => {
            eprintln!("error: --cell is required");
            return ExitCode::from(2);
        }
    };
    if let Err(e) = check_thread_env(opts.threads) {
        eprintln!("error: {e}");
        return ExitCode::from(2);
    }
    if let Some(ref exp) = opts.expected_cpus {
        if let Err(e) = verify_effective_affinity(exp, opts.observer_cpus.as_deref(), opts.threads, false) {
            eprintln!("error: {e}");
            return ExitCode::from(2);
        }
    }

    let arena = ArenaProvider::new();
    let team = (opts.threads > 1).then(|| {
        threadteam::Pool::builder()
            .threads(opts.threads)
            .acquire_timeout(Duration::from_secs(10))
            .build()
            .unwrap_or_else(|e| {
                eprintln!("error: pool build failed: {e}");
                std::process::exit(2);
            })
            .into_team(opts.threads)
            .unwrap_or_else(|e| {
                eprintln!("error: team creation failed: {e}");
                std::process::exit(2);
            })
    });

    if let Some(ref t) = team {
        let skips = t.pool().pin_skips();
        if skips != 0 {
            eprintln!(
                "error: threadteam skipped worker pinning {skips} time(s) for --threads {}",
                opts.threads
            );
            return ExitCode::from(2);
        }
    }
    if let Some(ref exp) = opts.expected_cpus {
        match verify_effective_affinity(
            exp,
            opts.observer_cpus.as_deref(),
            opts.threads,
            opts.threads > 1,
        ) {
            Ok(os_threads) => {
                eprintln!(
                    "# affinity: verified expected={exp} observer={} threads={} os_threads={os_threads}",
                    opts.observer_cpus.as_deref().unwrap_or("none"),
                    opts.threads
                );
            }
            Err(e) => {
                eprintln!("error: {e}");
                return ExitCode::from(2);
            }
        }
    }

    let res = match &team {
        None => {
            let mut exec = Exec::serial_with_workspace(&arena);
            assert_eq!(exec.budget(), 1);
            eprintln!("# threads: requested=1 pool=1 budget={}", exec.budget());
            dispatch(&opts, &cell, &mut exec)
        }
        Some(t) => {
            let pool = Pool::borrow(t.pool());
            let mut exec = Exec::from_token(
                t.exec(pool.size()),
                Some(pool.workspace()),
                BatchPolicy::default(),
            );
            assert_eq!(pool.size(), opts.threads);
            assert_eq!(exec.budget(), opts.threads);
            eprintln!(
                "# threads: requested={} pool={} budget={}",
                opts.threads,
                pool.size(),
                exec.budget()
            );
            let out = dispatch(&opts, &cell, &mut exec);
            drop(exec);
            let skips = t.pool().pin_skips();
            if out.is_ok() && skips != 0 {
                Err(format!(
                    "threadteam skipped worker pinning {skips} time(s) during execution"
                ))
            } else {
                out
            }
        }
    };

    match res {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::FAILURE
        }
    }
}
