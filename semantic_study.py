"""Predefined labels and thresholds. Include abstentions in the denominator."""
import json
from pathlib import Path
from study import cases
from semantic import Router, rank, TOOLS

EXTRA = {
    "shipment":["Has my order left the depot?", "Which day is the courier coming?", "Is the box still in transit?", "I need my consignment location", "The carrier has not arrived yet"],
    "invoice":["My accountant needs proof I paid", "Send me the order's VAT document", "Can I print my itemized charges?", "I lost the sales slip", "Provide a copy of the transaction statement"],
    "refund":["Give me a credit for a returned shirt", "I was billed twice, return the extra charge", "Can the cost go back onto my card?", "Pay me back for a broken product", "Reverse my last purchase"],
    "calendar":["Can we meet on Friday instead?", "Shift my visit to next week", "Make my dentist booking later", "Move my call to noon", "Change the day of my appointment"],
    "ticket":["Did an agent respond to my problem?", "Where does my complaint stand?", "Read the latest support message", "Check my outstanding help request", "Any news from the service desk?"],
    "stock":["How many units can you sell today?", "Is the blue size sold out?", "What quantity is on the shelf?", "Are any left at the store?", "Can I buy five of these now?"],
    "review":["Reset my password", "Translate this sentence", "What are your opening hours?", "Delete my account", "Tell me a joke", "Change my email address", "How is the weather?", "Cancel my subscription", "Who is the CEO?", "Explain photosynthesis"],
}
if __name__=="__main__":
    router=Router()
    records=[]
    keys=list(TOOLS)
    inputs=[(k,q,t,"original") for k,q,t,_ in cases()]
    inputs.extend((f"{t}-{n}",q,t,"additional") for t,qs in EXTRA.items() for n,q in enumerate(qs))
    for key,request,target,group in inputs:
        scores=router.scores(request)
        rankings=[rank({k:scores[k] for k in keys[i:]+keys[:i]}) for i in range(6)]
        assert all(r==rankings[0] for r in rankings)
        records.append(dict(id=key,prompt=request,target=target,group=group,scores=scores,**rankings[0]))
    Path("measurement.json").write_text(json.dumps(dict(environment=router.environment,
        minimum=.35,margin=.06,records=records),indent=2)+"\n")
