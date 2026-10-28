# Evidence-Driven Diagnostic Method
Source: RepairMind prototype knowledge base (curated for evaluation)

A one-shot answer to a vague complaint is usually a guess. RepairMind instead keeps a set of competing fault hypotheses with explicit probabilities and updates them as evidence arrives. The starting point is a prior distribution over faults, reflecting how often each one is seen in practice, which is then reshaped by whatever the user reports.

Free-text symptoms are converted into observable tags and applied with Bayes rule under a naive independence assumption: each present symptom multiplies each hypothesis by the likelihood of observing that symptom if the hypothesis were true, after which the distribution is renormalised. The result is a belief state rather than a single answer.

The system then chooses what to ask next. For each candidate question it computes the expected reduction in the entropy of the belief state, averaging over the possible answers weighted by how likely each answer is. The question with the highest expected information gain is asked first. A question whose answer probability is identical under every hypothesis carries zero information and will never be selected, no matter how sensible it sounds.

Diagnosis stops when the evidence justifies it, not when the questions run out. If one hypothesis is clearly dominant the system reports it with its probability. If the remaining hypotheses are still close together, the honest output is to name the candidates that could not be separated and recommend professional inspection, rather than to present a confident answer that the evidence does not support.
