"""AUTO-1 prototype: model-based building facts by zero-shot image-text matching (SigLIP, Apache-2.0 weights).

Input: rectified facade crops from facade_facts.rectify (one building, one or more views). For each fact a fixed set
of text prompts is scored against each crop; logits are averaged over views and the best prompt wins. Prompts were
written before any scoring (handoffs/AUTO-1-1.md, AUTO-1-final.md) and are not tuned on the ground truth.

Needs torch + transformers (an isolated venv) and a local model directory (no network access at run time:
`local_files_only=True`). Weights are loaded from safetensors; no remote code.
"""
import numpy as np

PROMPTS = {
    "shop": [("a photo of a shop front with large display windows on the ground floor", True),
             ("a photo of a residential house front with a door and small windows on the ground floor", False)],
    "material": [("a photo of a red brick building", "brick"),
                 ("a photo of a painted building facade", "painted")],
    "frame_light": [("a building with white window frames", True),
                    ("a building with dark window frames", False)],
    "cornice": [("a building with a decorative cornice at the top of the facade", True),
                ("a building with a plain flat top without a cornice", False)],
    "cornice_bracketed": [("a building with a bracketed wooden cornice", True),
                          ("a building with a plain cornice", False)],
    "shutters": [("windows with open shutters beside them", True),
                 ("windows without shutters", False)],
    "awning": [("a storefront with a fabric awning", True),
               ("a storefront without an awning", False)],
    "floors": [("a one-storey building", 1), ("a two-storey building", 2),
               ("a three-storey building", 3), ("a four-storey building", 4)],
}


def pad_square(rgb, fill=127):
    """Pad an HxWx3 uint8 array to a square (keeps proportions; the processor resizes to 224)."""
    h, w = rgb.shape[:2]
    s = max(h, w)
    out = np.full((s, s, 3), fill, np.uint8)
    out[(s - h) // 2:(s - h) // 2 + h, (s - w) // 2:(s - w) // 2 + w] = rgb
    return out


class ZeroShot:
    def __init__(self, model_dir, threads=2):
        import os
        import torch
        from tokenizers import Tokenizer
        from transformers import AutoImageProcessor, AutoModel
        torch.set_num_threads(threads)
        self.torch = torch
        self.model = AutoModel.from_pretrained(model_dir, local_files_only=True, use_safetensors=True).eval()
        self.img_proc = AutoImageProcessor.from_pretrained(model_dir, local_files_only=True)
        # fast tokenizer file (no SentencePiece needed); SigLIP text was trained padded to 64 with the eos id
        tok = Tokenizer.from_file(os.path.join(model_dir, "tokenizer.json"))
        pad = tok.token_to_id("</s>")
        tok.enable_truncation(64)
        tok.enable_padding(length=64, pad_id=pad, pad_token="</s>")
        texts = [t for opts in PROMPTS.values() for t, _ in opts]
        ids = torch.tensor([e.ids for e in tok.encode_batch(texts)])
        with torch.no_grad():
            te = self.model.get_text_features(input_ids=ids)
            te = te.pooler_output if hasattr(te, "pooler_output") else te
        self.text = te / te.norm(dim=-1, keepdim=True)
        self.index = {}
        k = 0
        for fact, opts in PROMPTS.items():
            self.index[fact] = list(range(k, k + len(opts)))
            k += len(opts)

    def logits(self, images):
        """images: list of HxWx3 uint8 arrays -> (n_images, n_texts) logits."""
        torch = self.torch
        with torch.no_grad():
            ii = self.img_proc(images=[pad_square(a) for a in images], return_tensors="pt")
            ie = self.model.get_image_features(**ii)
            ie = ie.pooler_output if hasattr(ie, "pooler_output") else ie
            ie = ie / ie.norm(dim=-1, keepdim=True)
            lg = ie @ self.text.T * self.model.logit_scale.exp() + self.model.logit_bias
        return lg.numpy()


def decide(logits):
    """Mean logits over views -> {fact: {value, confidence, margin}} (confidence = softmax share of the winner)."""
    m = np.asarray(logits).mean(0)
    out = {}
    k = 0
    for fact, opts in PROMPTS.items():
        sub = m[k:k + len(opts)]
        k += len(opts)
        p = np.exp(sub - sub.max())
        p /= p.sum()
        j = int(sub.argmax())
        srt = np.sort(sub)
        out[fact] = {"value": opts[j][1], "confidence": round(float(p[j]), 3),
                     "margin": round(float(srt[-1] - srt[-2]), 3)}
    return out
