//! Thin entry point: the model lives in `baseagent::models::zi_traders` (src/models/zi_traders.rs).
fn main() {
    let code = baseagent::models::zi_traders::main_with_args(std::env::args().collect());
    if code != 0 {
        std::process::exit(code);
    }
}
