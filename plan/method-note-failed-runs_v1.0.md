# Method note: failed runs (v1.0, 25 December 2026)
This note covers arms that make one model call per site.
- A run counts as failed when it does not end as "ok", or when its findings cannot be read. Examples: an invalid format, a refusal or a cut-off answer.
- A failed run is not repeated to get a better result. It is repeated only when no answer was given or billed.
- Running a site again because the rubric version changed is not a repeat. Results under different rubric versions are never mixed.
- The planted problems of a failed site count as misses, so a failed run gets no credit for problems it did not report.
- A failed site is left out of the false-signal rate, because an arm that says nothing cannot raise a false alarm.
- The number of failed runs is always reported beside the score.
- If 20% or more of an arm's runs fail, its results are reported as unreliable. This is a reporting rule; the scorer does not apply it.
- The rules for arms that make several calls per site, including partly failed runs, are set before those arms are built.
