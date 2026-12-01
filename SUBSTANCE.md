# Substance: Whamm monitor overhead across compiler tiers

## What an expert learns

In V8 on aarch64, moving the same Whamm-instrumented PolyBench programs from Liftoff to TurboFan cut the global counters' cost per unit of program time to 0.30 and 0.38 of its Liftoff value and raised the per-site monitors' 2.12 and 2.24 times, with all 23 programs moving the same way beyond run-to-run noise, even though TurboFan runs Whamm's per-site probes as cheaply as a minimal load, add and store at the same addresses (G 1.00), so in V8 a relative overhead measured on the baseline tier did not carry over to the optimizing tier, and which way it moved depended on whether the monitor kept its state in globals or in per-site records in a separate memory.

Evidence: C3, C4, C8 and C19 in `claims.json`.

## Strongest objection

K compares cost shares, not monitor speeds. If TurboFan speeds up PolyBench's loops more than any compiler can speed up one load and one store per probe, K rises above 1 even when the monitor code is as good as it can be. The doubling may then say only that the programs got faster, and Section 5.2.4's expectation, which is about monitor code speed, would be untouched.

The objection is partly right, and the findings are written to match it. The study does not claim that Whamm's per-site code is slow on TurboFan: the control shows it costs what a minimal probe costs (G 1.00, C8), which agrees with the paper's expectation if the minimal probe counts as optimal. The result shows a transfer problem. On these programs, a per-site monitor's share measured on Liftoff understates its share on TurboFan by a factor of 2.12 to 2.24, and a global counter's share on Liftoff overstates its share on TurboFan by a factor of 2.6 to 3.4 (the reciprocals of 0.382 and 0.298).

An authored diagnostic computed after the results were seen (C12) splits K into its two factors. TurboFan ran the uninstrumented programs 2.24 times as fast as Liftoff and left the per-site monitors' absolute overhead at 0.95 and 1.00 of its Liftoff value, against 0.13 and 0.17 for the global counters, and the clean rerun gives the same split. For per-site records the optimizing tier removed almost none of the monitor's absolute cost, while it removed most of the global counters'.

The split cannot tell the probes' own loads and stores apart from optimizations of the program that the probes prevent. Every number also comes from one aarch64 laptop, where a counter update is a load, an add and a store. Footnote 9 of the paper describes x86-64, where an optimizing compiler could fold the update into one instruction, and that case is untested.

## Auditor verdict

The substance statement is accepted, and the package is not thin. The reviewer worked in a context separate from the one that produced the results, which is not independent replication.

- Every number in the two sections above matches its claim, and each claim matches its evidence at the precision shown. K for all eight cells, the minimal probe's K and the absolute-overhead split behind C12 and C13 were recomputed from the raw cell files of both runs with code written from PROTOCOL.md alone, without the package's scripts or validator, and they agree with the stored values.
- An expert learns something the paper's setup could not show, since Wizard has no optimizing compiler (the paper's Section 7). On V8's optimizing tier, a relative overhead measured on the baseline tier moved by a factor of 2.1 to 3.4, up for the per-site monitors and down for the global counters, while the control shows that Whamm's per-site code costs no more than a minimal probe there. On the baseline tiers the control also finds a cost Whamm's emitter can remove: its sequence costs 1.61 and 2.25 times the minimal probe's absolute overhead on Winch (C9, C10).
- The sentence now names V8, because the rule it states does not hold in wasmtime. There the two global counters moved in opposite directions (icount 0.45, imix 1.53; C5), and the per-site to global contrast is small (0.945; C19).
- The objection leaves out one alternative. In all 29 hotness and 29 instr-coverage modules built here, the probes load and store their records in memory 2, a memory Whamm adds to the program, while icount and imix update Wasm globals. The contrast cannot tell per-site records apart from accesses to a non-default memory, and no control moves the records into memory 0 or into globals. Record layout is part of the cost on the optimizing tiers: Whamm's 32-byte records cost 1.41 and 1.32 times dense 4-byte counters there, against 1.16 and 1.08 on the baseline tiers (C34). So the lesson compares globals with records in a separate memory, and whether per-site records cost more for any other reason is untested.
- The limits in the objection apply to the lesson as well: one aarch64 laptop, execution-only timing and the untested x86-64 case of footnote 9.
