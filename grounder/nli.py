"""Advisory classifier. No model downloads at verification time."""
from functools import lru_cache
from pathlib import Path

REVISION = "fa2804872c3b4bd748f38c0185cc85775361e735"


class Reviewer:
    def __init__(self, directory):
        if not Path(directory).is_dir():
            raise ValueError("Set GROUNDER_NLI_DIR to a local NLI model directory")
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.torch = torch
        self.tokenize = AutoTokenizer.from_pretrained(directory, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(directory, local_files_only=True).eval()
        self.limit = min(self.tokenize.model_max_length, self.model.config.max_position_embeddings)
        self.labels = self.model.config.id2label
        if set(self.labels.values()) != {"entailment", "neutral", "contradiction"}:
            raise ValueError("NLI model must define explicit entailment, neutral and contradiction labels")

    @lru_cache(maxsize=128)
    def __call__(self, premise, hypothesis):
        pair = self.tokenize(premise, hypothesis, truncation=False, return_tensors="pt")
        if pair["input_ids"].shape[-1] > self.limit:
            return dict(reason="pair_too_long", revision=REVISION)
        with self.torch.inference_mode():
            values = self.model(**pair).logits[0].softmax(dim=-1).tolist()
        probs = {self.labels[i]: value for i, value in enumerate(values)}
        return dict(label=max(probs, key=probs.get), probabilities=probs, revision=REVISION)
