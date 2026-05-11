from sentence_transformers import SentenceTransformer, util

_model = None

def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model

def topic_relevance(user_answer, topic):
    m = _get_model()
    emb1 = m.encode(user_answer, convert_to_tensor=True)
    emb2 = m.encode(topic, convert_to_tensor=True)
    score = util.pytorch_cos_sim(emb1, emb2)
    return round(float(score[0][0]) * 100, 2)