//! Short-side routing sweep harness for tensor4all/tcontract-rs#160 (step p264.1).
//!
//! Measures `plan` (default planner), `faer` (`FaerLimit::NONE`), and `packed`
//! (`PlanConfig::packed()`) across both short-side orientations (`short_m` and
//! `short_n`), adjacent crossover sizes, and thick/square candidate controls,
//! for f64/f32/c64/c32 at 1T and 4T.
//!
//! Every arm is verified against an independent naive f64/Complex64 triple-loop
//! numerical reference before any timing pass; any verification failure aborts
//! with exit code 1 and prints no timing rows for that arm.

use std::hint::black_box;
use std::path::Path;
use std::process::ExitCode;
use std::time::{Duration, Instant};

use num_complex::{Complex, Complex32, Complex64};
use rand::Rng;
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use strided_view::{StridedView, StridedViewMut};
use tcontract::api::{DType, DotGeneral, LayoutSpec, OperandSpec, Problem, Scalar};
use tcontract::{FaerLimit, Plan, PlanConfig, Reason};
use tcontract_exec::{ArenaProvider, BatchPolicy, Exec, Pool};
use tcontract_kernel::Element;

const THREAD_ENV_VARS: [&str; 3] = [
    "RAYON_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
];

#[derive(Clone, Copy, Debug)]
struct CaseSpec {
    workload: &'static str,
    orientation: &'static str,
    m: usize,
    n: usize,
    k: usize,
}

impl CaseSpec {
    fn id(&self) -> String {
        let prefix = match self.orientation {
            "short_m" => "sm",
            "short_n" => "sn",
            _ => "ctrl",
        };
        format!("{prefix}_{}x{}x{}", self.m, self.k, self.n)
    }

    fn short_side(&self) -> usize {
        self.m.min(self.n)
    }

    fn volume(&self) -> u64 {
        (self.m as u64) * (self.n as u64) * (self.k as u64)
    }
}

fn build_cases() -> Vec<CaseSpec> {
    let mut out = Vec::new();
    // Family A: #160 motivating (k=141, L=282) sweep across FaerLimit boundary (s=3 -> 4)
    // and adjacent crossover sizes up to thick shapes.
    let s_141 = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64];
    for s in s_141 {
        out.push(CaseSpec {
            workload: "tenferro_141x282_short_m",
            orientation: "short_m",
            m: s,
            k: 141,
            n: 282,
        });
    }
    for s in s_141 {
        out.push(CaseSpec {
            workload: "tenferro_141x282_short_n",
            orientation: "short_n",
            m: 282,
            k: 141,
            n: s,
        });
    }

    // Family B: larger (k=282, L=564) where even s=1 has volume 159,048 > 2^17 (c64 FaerLimit),
    // directly probing the T=1 candidate and thin-side crossover above FaerLimit.
    let s_282 = [1, 2, 4, 8, 16, 32, 64];
    for s in s_282 {
        out.push(CaseSpec {
            workload: "large_282x564_short_m",
            orientation: "short_m",
            m: s,
            k: 282,
            n: 564,
        });
    }
    for s in s_282 {
        out.push(CaseSpec {
            workload: "large_282x564_short_n",
            orientation: "short_n",
            m: 564,
            k: 282,
            n: s,
        });
    }

    // Family C: thick / square candidate controls (high-volume shapes expected to stay on
    // the packed route; whether packed outperforms faer is measured, not assumed).
    let controls = [
        (141, 141, 282),
        (282, 141, 282),
        (128, 128, 128),
        (256, 256, 256),
        (512, 512, 512),
    ];
    for (m, k, n) in controls {
        out.push(CaseSpec {
            workload: "control",
            orientation: "control",
            m,
            k,
            n,
        });
    }

    out
}

#[derive(Clone, Debug)]
struct Opts {
    dtype: String,
    threads: usize,
    rev: String,
    host: String,
    mhz: Option<u64>,
    nproc: usize,
    job_id: String,
    expected_cpus: Option<String>,
    observer_cpus: Option<String>,
    case_filter: Option<String>,
    warmup_ms: u64,
    warmup_calls: usize,
    runs: usize,
    verify_only: bool,
}

fn parse_opts() -> Result<Opts, String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut dtype = None;
    let mut threads = None;
    let mut rev = None;
    let mut host = None;
    let mut mhz = None;
    let mut nproc = None;
    let mut job_id = None;
    let mut expected_cpus = None;
    let mut observer_cpus = None;
    let mut case_filter = None;
    let mut warmup_ms = 600u64;
    let mut warmup_calls = 3usize;
    let mut runs = 25usize;
    let mut verify_only = false;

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
            "--expected-cpus" => {
                i += 1;
                expected_cpus = args.get(i).cloned();
            }
            "--observer-cpus" => {
                i += 1;
                observer_cpus = args.get(i).cloned();
            }
            "--case" => {
                i += 1;
                case_filter = args.get(i).cloned();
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
            "--runs" => {
                i += 1;
                let v = args.get(i).ok_or("--runs requires a value")?;
                runs = v.parse::<usize>().map_err(|_| format!("bad --runs {v}"))?;
            }
            "--verify-only" => {
                verify_only = true;
            }
            other => return Err(format!("unknown argument: {other}")),
        }
        i += 1;
    }

    let dtype = dtype.ok_or("--dtype is required (f64|f32|c64|c32)")?;
    if !matches!(dtype.as_str(), "f64" | "f32" | "c64" | "c32") {
        return Err(format!("unsupported --dtype {dtype}"));
    }
    let threads = threads.ok_or("--threads is required (1|4)")?;
    if threads == 0 {
        return Err("--threads must be >= 1".to_string());
    }
    let rev = rev.ok_or("--rev <40-hex> is required")?;
    if rev.len() != 40 || !rev.chars().all(|c| c.is_ascii_hexdigit()) {
        return Err(format!("--rev must be a full 40-hex commit SHA, got {rev:?}"));
    }
    let host = host.ok_or("--host is required")?;
    let nproc = nproc.ok_or("--nproc is required")?;
    let job_id = job_id.ok_or("--job-id is required")?;
    if runs == 0 {
        return Err("--runs must be >= 1".to_string());
    }
    if !verify_only && expected_cpus.is_none() {
        return Err("--expected-cpus is required for timing runs (pass --verify-only to skip)".to_string());
    }
    if !verify_only && warmup_ms < 500 {
        return Err(format!(
            "--warmup-ms must be >= 500 for time-based priming, got {warmup_ms}"
        ));
    }

    Ok(Opts {
        dtype,
        threads,
        rev,
        host,
        mhz,
        nproc,
        job_id,
        expected_cpus,
        observer_cpus,
        case_filter,
        warmup_ms,
        warmup_calls,
        runs,
        verify_only,
    })
}

fn parse_cpu_list(spec: &str) -> Result<Vec<usize>, String> {
    let trimmed = spec.trim();
    if trimmed.is_empty() {
        return Err("empty CPU list".to_string());
    }
    let mut out = Vec::new();
    for part in trimmed.split(',') {
        let p = part.trim();
        if p.is_empty() {
            return Err(format!("invalid empty element in CPU list {spec:?}"));
        }
        if let Some((a, b)) = p.split_once('-') {
            let lo: usize = a
                .trim()
                .parse()
                .map_err(|_| format!("invalid CPU range start in {spec:?}"))?;
            let hi: usize = b
                .trim()
                .parse()
                .map_err(|_| format!("invalid CPU range end in {spec:?}"))?;
            if lo > hi {
                return Err(format!("descending CPU range {lo}-{hi} in {spec:?}"));
            }
            out.extend(lo..=hi);
        } else {
            let cpu: usize = p
                .parse()
                .map_err(|_| format!("invalid CPU id {p:?} in {spec:?}"))?;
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
    Err(format!(
        "missing Cpus_allowed_list in {}",
        status_path.display()
    ))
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
        return Err("effective CPU affinity verification requires Linux /proc".to_string());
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
            return Err("no OS threads found under /proc/self/task".to_string());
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
            if !val.trim().is_empty() && val.trim() != requested.to_string() {
                return Err(format!("{var}={val} conflicts with --threads {requested}"));
            }
        }
    }
    Ok(())
}

trait SweepScalar: Scalar {
    const DTYPE: DType;
    const FLOPS_PER_FMA: f64;
    const TOL: f64;

    fn random_vec(len: usize, seed: u64) -> Vec<Self>;
    fn to_c64(self) -> Complex64;
}

impl SweepScalar for f64 {
    const DTYPE: DType = DType::F64;
    const FLOPS_PER_FMA: f64 = 2.0;
    const TOL: f64 = 1e-10;

    fn random_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        (0..len).map(|_| rng.gen_range(-1.0..1.0)).collect()
    }

    fn to_c64(self) -> Complex64 {
        Complex64::new(self, 0.0)
    }
}

impl SweepScalar for f32 {
    const DTYPE: DType = DType::F32;
    const FLOPS_PER_FMA: f64 = 2.0;
    const TOL: f64 = 2e-3;

    fn random_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        (0..len).map(|_| rng.gen_range(-1.0f32..1.0f32)).collect()
    }

    fn to_c64(self) -> Complex64 {
        Complex64::new(self as f64, 0.0)
    }
}

impl SweepScalar for Complex64 {
    const DTYPE: DType = DType::C64;
    const FLOPS_PER_FMA: f64 = 8.0;
    const TOL: f64 = 1e-10;

    fn random_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        (0..len)
            .map(|_| Complex::new(rng.gen_range(-1.0..1.0), rng.gen_range(-1.0..1.0)))
            .collect()
    }

    fn to_c64(self) -> Complex64 {
        self
    }
}

impl SweepScalar for Complex32 {
    const DTYPE: DType = DType::C32;
    const FLOPS_PER_FMA: f64 = 8.0;
    const TOL: f64 = 2e-3;

    fn random_vec(len: usize, seed: u64) -> Vec<Self> {
        let mut rng = ChaCha8Rng::seed_from_u64(seed);
        (0..len)
            .map(|_| Complex::new(rng.gen_range(-1.0f32..1.0f32), rng.gen_range(-1.0f32..1.0f32)))
            .collect()
    }

    fn to_c64(self) -> Complex64 {
        Complex64::new(self.re as f64, self.im as f64)
    }
}

/// Independent naive triple-loop numerical reference in f64/Complex64 arithmetic.
/// Column-major A[m, k], B[k, n], D[m, n].
fn naive_matmul_ref<T: SweepScalar>(a: &[T], b: &[T], m: usize, n: usize, k: usize) -> Vec<Complex64> {
    let mut out = vec![Complex64::new(0.0, 0.0); m * n];
    for j in 0..n {
        let b_col = &b[j * k..(j + 1) * k];
        let out_col = &mut out[j * m..(j + 1) * m];
        for p in 0..k {
            let bv = b_col[p].to_c64();
            let a_col = &a[p * m..(p + 1) * m];
            for i in 0..m {
                out_col[i] += a_col[i].to_c64() * bv;
            }
        }
    }
    out
}

fn max_rel_error<T: SweepScalar>(got: &[T], want: &[Complex64]) -> Result<f64, String> {
    if got.len() != want.len() {
        return Err(format!("length mismatch: {} vs {}", got.len(), want.len()));
    }
    let mut max_abs_err = 0.0f64;
    let mut max_abs_ref = 0.0f64;
    for (&g, &w) in got.iter().zip(want.iter()) {
        let gv = g.to_c64();
        if !gv.re.is_finite() || !gv.im.is_finite() {
            return Err(format!("non-finite output element: {gv:?}"));
        }
        let err = (gv - w).norm();
        let r = w.norm();
        if err > max_abs_err {
            max_abs_err = err;
        }
        if r > max_abs_ref {
            max_abs_ref = r;
        }
    }
    let rel = max_abs_err / max_abs_ref.max(1e-30);
    if rel > T::TOL {
        return Err(format!(
            "rel_err={rel:.3e} exceeds tol={:.3e} (max_abs_err={max_abs_err:.3e}, max_abs_ref={max_abs_ref:.3e})",
            T::TOL
        ));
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

fn samples_ns(prime: Duration, warmup: usize, runs: usize, mut f: impl FnMut()) -> Vec<f64> {
    let start = Instant::now();
    while start.elapsed() < prime {
        f();
    }
    for _ in 0..warmup {
        f();
    }
    let mut s = Vec::with_capacity(runs);
    for _ in 0..runs {
        let t0 = Instant::now();
        f();
        s.push(t0.elapsed().as_nanos() as f64);
    }
    s.sort_by(f64::total_cmp);
    s
}

fn run_typed<T: SweepScalar>(opts: &Opts, cases: &[CaseSpec], exec: &mut Exec<'_>) -> Result<(), String> {
    if !opts.verify_only {
        println!(
            "rev,host,mhz,nproc,threads,job_id,dtype,workload,orientation,case,m,n,k,short_side,volume,arm,route_algorithm,route_reason,packed_family,packed_mr_nr,packed_swapped,tuning_class,verify_status,verify_rel_err,samples,median_ns,min_ns,p25_ns,p75_ns,max_ns,iqr_pct,gflops,samples_ns"
        );
    }

    let prime = Duration::from_millis(opts.warmup_ms);
    let arms: [(&str, PlanConfig); 3] = [
        ("plan", PlanConfig::default()),
        (
            "faer",
            PlanConfig {
                faer_limit: FaerLimit::NONE,
                ..PlanConfig::default()
            },
        ),
        ("packed", PlanConfig::packed()),
    ];

    for (idx, case) in cases.iter().enumerate() {
        let case_id = case.id();
        if let Some(filter) = &opts.case_filter {
            if !case_id.contains(filter.as_str()) && !case.workload.contains(filter.as_str()) {
                continue;
            }
        }

        let seed_base = (idx as u64 + 1) * 0x9E37_79B9_7F4A_7C15u64;
        let a = T::random_vec(case.m * case.k, seed_base ^ 0x1111_2222);
        let b = T::random_vec(case.k * case.n, seed_base ^ 0x3333_4444);
        let reference = naive_matmul_ref(&a, &b, case.m, case.n, case.k);

        let op_spec = |d: [usize; 2]| {
            OperandSpec::new(LayoutSpec::new(&d, &[1, d[0] as isize], 0).expect("layout"))
        };
        let dot = DotGeneral::new(&[1], &[0], &[], &[]);
        let problem = Problem::from_dot_general(
            T::DTYPE,
            op_spec([case.m, case.k]),
            op_spec([case.k, case.n]),
            op_spec([case.m, case.n]),
            &dot,
        )
        .map_err(|e| format!("{case_id}: Problem::from_dot_general failed: {e}"))?;

        let av = StridedView::new(&a, &[case.m, case.k], &[1, case.m as isize], 0)
            .map_err(|e| format!("{case_id}: view A: {e}"))?;
        let bv = StridedView::new(&b, &[case.k, case.n], &[1, case.k as isize], 0)
            .map_err(|e| format!("{case_id}: view B: {e}"))?;
        let one = <T as Element>::one();

        // Build and verify ALL arms before timing ANY arm for this case.
        let mut prepared = Vec::with_capacity(arms.len());
        for (arm_name, cfg) in &arms {
            let plan = Plan::<T>::new(&problem, cfg)
                .map_err(|e| format!("{case_id} {arm_name}: Plan::new failed: {e}"))?;
            let mut d = vec![<T as Element>::zero(); case.m * case.n];
            {
                let mut dv = StridedViewMut::new(&mut d, &[case.m, case.n], &[1, case.m as isize], 0)
                    .map_err(|e| format!("{case_id} {arm_name}: view D: {e}"))?;
                plan.execute_into(exec, one, &av, &bv, &mut dv)
                    .map_err(|e| format!("{case_id} {arm_name}: verify execute failed: {e}"))?;
            }
            let rel_err = max_rel_error(&d, &reference)
                .map_err(|e| format!("{case_id} {arm_name} ({} {}T): verify failed: {e}", opts.dtype, opts.threads))?;
            prepared.push((*arm_name, plan, rel_err));
        }

        if opts.verify_only {
            eprintln!(
                "VERIFY OK {} {} {}T ({}x{}x{}): plan={:.2e} faer={:.2e} packed={:.2e}",
                case_id,
                opts.dtype,
                opts.threads,
                case.m,
                case.k,
                case.n,
                prepared[0].2,
                prepared[1].2,
                prepared[2].2
            );
            continue;
        }

        let mut d_buf = vec![<T as Element>::zero(); case.m * case.n];
        let flops = T::FLOPS_PER_FMA * (case.volume() as f64);

        for (arm_name, plan, rel_err) in prepared {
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

            let mhz = read_live_mhz(opts.mhz);
            let s = samples_ns(prime, opts.warmup_calls, opts.runs, || {
                let mut dv = StridedViewMut::new(&mut d_buf, &[case.m, case.n], &[1, case.m as isize], 0)
                    .expect("view D");
                plan.execute_into(exec, one, black_box(&av), black_box(&bv), &mut dv)
                    .expect("exec");
                black_box(d_buf.as_ptr());
            });

            let q = |k: usize| s[(s.len() - 1) * k / 4];
            let median = s[s.len() / 2];
            let min_ns = q(0);
            let p25 = q(1);
            let p75 = q(3);
            let max_ns = q(4);
            let iqr_pct = if median > 0.0 {
                100.0 * (p75 - p25) / median
            } else {
                0.0
            };
            let gflops = if median > 0.0 { flops / median } else { 0.0 };
            let samples_str: String = s
                .iter()
                .map(|x| format!("{x:.0}"))
                .collect::<Vec<_>>()
                .join(";");

            println!(
                "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},ok,{:.3e},{},{:.1},{:.1},{:.1},{:.1},{:.1},{:.2},{:.3},{}",
                opts.rev,
                opts.host,
                mhz,
                opts.nproc,
                opts.threads,
                opts.job_id,
                opts.dtype,
                case.workload,
                case.orientation,
                case_id,
                case.m,
                case.n,
                case.k,
                case.short_side(),
                case.volume(),
                arm_name,
                algo,
                reason,
                family,
                mr_nr,
                swapped,
                tclass,
                rel_err,
                s.len(),
                median,
                min_ns,
                p25,
                p75,
                max_ns,
                iqr_pct,
                gflops,
                samples_str,
            );
        }
    }

    Ok(())
}

fn main() -> ExitCode {
    let opts = match parse_opts() {
        Ok(o) => o,
        Err(e) => {
            eprintln!("error: {e}");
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

    let cases = build_cases();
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
                "error: threadteam skipped worker pinning {skips} time(s) for --threads {} (possible cpuset mismatch)",
                opts.threads
            );
            return ExitCode::from(2);
        }
    }

    if let Some(ref exp) = opts.expected_cpus {
        // After into_team(width > 1), threadteam pins reserved member threads to
        // distinct single CPUs inside the caller's mask S while restoring the main
        // thread to S. Require main thread == expected, every OS thread ⊆ expected,
        // and union(all OS threads) == expected.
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
            dispatch(&opts, &cases, &mut exec)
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
            let out = dispatch(&opts, &cases, &mut exec);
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

fn dispatch(opts: &Opts, cases: &[CaseSpec], exec: &mut Exec<'_>) -> Result<(), String> {
    match opts.dtype.as_str() {
        "f64" => run_typed::<f64>(opts, cases, exec),
        "f32" => run_typed::<f32>(opts, cases, exec),
        "c64" => run_typed::<Complex64>(opts, cases, exec),
        "c32" => run_typed::<Complex32>(opts, cases, exec),
        other => Err(format!("unsupported dtype {other}")),
    }
}
