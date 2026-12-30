"""Local MiniLM inference. Only fact embeddings are cached. Questions are never cached."""
from functools import lru_cache
from threading import Lock

lock = Lock()


@lru_cache(maxsize=1)
def model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file("/opt/model/tokenizer.json")
    tokenizer.enable_truncation(max_length=128)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = opts.enable_mem_pattern = False
    session = ort.InferenceSession("/opt/model/model.onnx", opts, providers=["CPUExecutionProvider"])
    return tokenizer, session


def embed(text):
    import numpy as np

    tokenizer, session = model()
    encoding = tokenizer.encode(text)
    inputs = {"input_ids": encoding.ids, "attention_mask": encoding.attention_mask,
              "token_type_ids": encoding.type_ids}
    feed = {i.name: np.array([inputs[i.name]], dtype=np.int64) for i in session.get_inputs()}
    # No padding for single sentences. Mean pool over all non-padding tokens.
    vector = session.run(None, feed)[0][0].mean(axis=0)
    return vector / max(float(np.linalg.norm(vector)), 1e-9)


fact_embedding = lru_cache(maxsize=128)(embed)


def rank(question, facts, starts):
    with lock:
        query = embed(question)
        candidates = [(float(query @ fact_embedding(f"{f.title}. {starts[f.title]}. {f.text}")), f.title)
                      for f in facts]
        score, title = max(candidates)
        return starts[title] if score >= .19 else "Insufficient evidence"
