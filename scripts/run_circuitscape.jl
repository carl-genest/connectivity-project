#!/usr/bin/env julia
"""
Multi-threaded Circuitscape.jl execution wrapper.

Usage:
    julia --threads 4 scripts/run_circuitscape.jl [config/circuitscape.ini]
"""

using Circuitscape

repo_root = normpath(joinpath(@__DIR__, ".."))
ini_rel = length(ARGS) >= 1 ? ARGS[1] : joinpath("config", "circuitscape.ini")
ini_path = isabspath(ini_rel) ? ini_rel : joinpath(repo_root, ini_rel)

if !isfile(ini_path)
    error("Circuitscape configuration file not found: $(ini_path)")
end

mkpath(joinpath(repo_root, "outputs"))

println("Running Circuitscape.jl...")
println("  Config  : $(ini_path)")
println("  Threads : $(Threads.nthreads())")

# Run from repo root so relative paths in the .ini file resolve cleanly
cd(repo_root) do
    t0 = time()
    res = Circuitscape.compute(ini_path)
    elapsed = round(time() - t0; digits=2)
    println("\nCircuitscape.jl completed in $(elapsed) s.")
    println("Effective pairwise resistance matrix:")
    display(res)
    println()
end
