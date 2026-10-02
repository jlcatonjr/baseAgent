//! Thin entry point: the model lives in `baseagent::models::schelling` (src/models/schelling.rs).
fn main() {
    let code = baseagent::models::schelling::main_with_args(std::env::args().collect());
    if code != 0 {
        std::process::exit(code);
    }
}
