//! Thin entry point: the model lives in `baseagent::models::dga` (src/models/dga.rs).
fn main() {
    let code = baseagent::models::dga::main_with_args(std::env::args().collect());
    if code != 0 {
        std::process::exit(code);
    }
}
