//! Thin entry point: the model lives in `baseagent::models::sugarscape` (src/models/sugarscape.rs).
fn main() {
    let code = baseagent::models::sugarscape::main_with_args(std::env::args().collect());
    if code != 0 {
        std::process::exit(code);
    }
}
