# Exploratory Kimi provider follow-up

Validation remains pending. This is an operational follow-up to development study
`5a9437e4076f604b04413807011faf8a4b34a866a6729160b92bcfca16916515`.

Together's Kimi K3.1 Pro endpoint repeatedly returned HTTP 429 during the frozen run,
including after lower concurrency, paced requests and shared provider cooldowns.
Completed and failed Together attempts are retained. At the time of this decision,
the original eight-model matrix is incomplete; five other models have complete
submatrices and Qwen and Gemini are still running. This amendment follows observation
of development outcomes and is not a preregistration or independent confirmation.

The authenticated DeepInfra model catalog lists `moonshotai/Kimi-K3.1-Pro`. Evaluate
that named model through DeepInfra as a separate model/provider configuration. Use
the same eight development roots, paired variants, seven conditions, five trials,
12,000-character memory cap, 60-step ceiling, temperature 0.7, tool interface and
frozen scoring/source code. The new provider receives a separate manifest and run
directory. No Together trajectory is relabelled as a DeepInfra trajectory.

Provider serving implementations may differ even when model names match. Do not
claim provider equivalence. Any combined descriptive report must name the provider
and identify both source manifests, and must explicitly state that the original
Together-containing matrix remains incomplete. Partial Together results do not enter
the completed-model comparison. If this follow-up also cannot finish, report that
limitation rather than substituting another model without documentation.

This follow-up does not change the manuscript or the planned independent cohort.
