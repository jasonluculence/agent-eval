"""Compare routing prompts. Only the selected tool varies. No tool executes."""
from model_setup import load_model, publish, torch
from evaluate import compare

INTENTS = {
    "shipment": ["Track package", "Where is parcel", "When will order arrive", "Show delivery progress", "Find the courier for"],
    "invoice": ["Download the receipt for", "Show me my bill", "I need a tax invoice", "Get payment record", "Find the purchase receipt"],
    "refund": ["Refund this purchase", "I want my money back", "Reverse payment", "Reimburse me for", "Issue a credit for"],
    "calendar": ["Move appointment", "Reschedule meeting", "Change booking date", "Pick a different time for", "Postpone reservation"],
    "ticket": ["Check support request", "Show case activity", "Has anyone replied to case", "Look up help desk issue", "Find updates on complaint"],
    "stock": ["Is item available", "Check inventory", "How many are left of SKU", "Is this in stock", "Check warehouse quantity for"],
}
DESCRIPTIONS = [
    "parcel delivery and tracking", "bills and receipts", "return money",
    "change a reservation time", "support case updates", "product availability",
]
LABELS = "ABCDEF"


def cases():
    for intent, phrases in INTENTS.items():
        for index, phrase in enumerate(phrases):
            for ref in ("194", "AX32", "6105", "Q47"):
                yield f"{intent}-{index}-{ref}", f"{phrase} #{ref}", intent, ref


def prompt(request, detailed):
    menu = "\n".join(f"{k}. {tool}" + (f" ({hint})" if detailed else "")
                     for k, tool, hint in zip(LABELS, INTENTS, DESCRIPTIONS))
    return f"Select one tool for this request. Reply with only a letter.\n{menu}\nRequest: {request}"


def row(key, tool, ref):
    return dict(id=key, answer=tool, calls=[dict(tool=tool, args={"ref":ref})])


if __name__ == "__main__":
    tok, model, environment = load_model()
    options = [tok.encode(letter, add_special_tokens=False) for letter in LABELS]
    assert all(len(x) == 1 for x in options)
    tokens = [x[0] for x in options]
    tasks, baseline, candidate, observed = {}, {}, {}, []
    with torch.inference_mode():
        for key, request, target, ref in cases():
            tasks[key] = dict(id=key, expected=row(key,target,ref)["calls"],
                              allowed=list(INTENTS), answer=target)
            choices = []
            for detailed, records in enumerate((baseline, candidate)):
                conversation = [{"role":"user", "content":prompt(request, detailed)}]
                inputs = tok.apply_chat_template(conversation, add_generation_prompt=True,
                                                 return_tensors="pt")
                scores = model(input_ids=inputs).logits[0, -1, tokens]
                selection = list(INTENTS)[scores.argmax().item()]
                records[key] = row(key, selection, ref)
                choices.append(selection)
            observed.append([key,request,target,*choices])
    report = compare(tasks, baseline, candidate)
    report.pop("errors_by_id")
    publish("measured.json", dict(environment=environment, summary=report, rows=observed))
