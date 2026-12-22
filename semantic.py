"""Order-invariant routing. No external tool is invoked."""
import math
import re

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
TOOLS = {
    "shipment": "Shipment tracking. Locate a parcel and check its delivery or arrival date.",
    "invoice": "Invoice lookup. Retrieve a bill, receipt or proof of payment.",
    "refund": "Request a refund or reimbursement of money spent on a purchase.",
    "calendar": "Reschedule an appointment, meeting or reservation to another time or date.",
    "ticket": "Support ticket. Read a help desk case, complaint or reply from support.",
    "stock": "Inventory lookup. Check product stock levels and item availability.",
}


def rank(scores, minimum=0.35, margin=0.06):
    if len(scores)<2 or not all(math.isfinite(v) for v in scores.values()):
        raise ValueError("Require at least two finite scores")
    best, runner = sorted(scores,key=lambda key:(-scores[key],key))[:2]
    gap=scores[best]-scores[runner]
    return {"choice":best, "score":scores[best], "gap":gap,
            "route":best if scores[best]>=minimum and gap>=margin and gap>0 else "review"}


class Router:
    def __init__(self, tools=TOOLS):
        from model_setup import load_model
        self.tokenizer,self.model,self.environment=load_model(MODEL_ID,encoder=True,revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41")
        self.keys=sorted(tools)
        self.vectors=self.embed([tools[k] for k in self.keys])

    def embed(self, texts):
        import torch
        from torch.nn.functional import normalize
        if any(not t.strip() for t in texts):
            raise ValueError("Empty request")
        batch=self.tokenizer(texts, padding=True, return_tensors="pt", truncation=False)
        if batch.input_ids.size(1)>256:
            raise ValueError("Request exceeds 256 tokens")
        with torch.inference_mode():
            states=self.model(**batch).last_hidden_state
            mask=batch.attention_mask.unsqueeze(-1)
            return normalize((states*mask).sum(1)/mask.sum(1),p=2,dim=1)

    def scores(self, request):
        clean=re.sub(r"\s+#[a-zA-Z0-9_-]+\s*$","",request)
        query=self.embed([clean])[0]
        return dict(zip(self.keys,(self.vectors @ query).tolist()))


if __name__=="__main__":
    import json
    import sys
    router=Router()
    for request in sys.stdin:
        if request.strip():
            print(json.dumps(rank(router.scores(request.strip()))),flush=True)
