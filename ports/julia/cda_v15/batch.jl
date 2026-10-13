# The v15 batch program (conformance/PROTOCOL.md). stdin: the recorded code identity (canonical JSON, one
# line), then one run per line `world arm Q seed grid_step`. stdout: `<canonical_sha> <recorded_sha> <n_events>`
# per run, flushed. Many runs per process (Julia's start-up and compilation are paid once per shard).
#   julia --startup-file=no ports/julia/cda_v15/batch.jl < jobs.txt

include(joinpath(@__DIR__, "cda_v15.jl"))

function batch_main()
    code = readline(stdin)
    isempty(strip(code)) && (println("ERROR missing code identity line"); flush(stdout); return 1)
    try
        for line in eachline(stdin)
            isempty(strip(line)) && continue
            f = split(line, ' ')
            length(f) == 5 || error("bad run line: $(repr(line))")
            world, arm, qs, seeds, gs = f
            haskey(WORLDS, world) || error("unknown world $world")
            haskey(ARMS, arm) || error("unknown arm $arm (control arms only)")
            Q = qs == "none" ? NONE : parse(Int, qs)
            c, rec, n = hashes(String(world), String(arm), Q, parse(BigInt, seeds) |> s -> (typemin(Int) <= s <= typemax(Int) ? Int(s) : s), parse(Int, gs), code)
            println(c, ' ', rec, ' ', n)
            flush(stdout)
        end
    catch err
        println("ERROR ", replace(sprint(showerror, err), '\n' => ' '))
        flush(stdout)
        return 1
    end
    return 0
end

exit(batch_main())
