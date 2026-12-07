from resume import *
from coach import *
c=Coach(seed,6)
try:
 c.step(1);c.step(2);c.env.snapshot()
 def scores(o):
    with torch.inference_mode():
        return c.net(collate_ragged(Ragged.from_obs([o],np.array([MODE_RUN]))).to(torch.device('cpu')))[0].numpy().copy()
 idx=next(i for i,s in enumerate(c.o.labels) if "DEFEND" in s);c.step(idx);hands=set()
 original=c.o;base=scores(original);orders=set();delta=0
 for k in range(1,33):
    o=c.env.restore(reseed=k,first=idx)
    assert np.array_equal(o.tok_ints,original.tok_ints) and np.array_equal(o.tok_feats,original.tok_feats)
    orders.add(o.tok_priv.tobytes())
    delta=max(delta,float(np.max(np.abs(scores(o)-base))))
    c.o=o;c.step(o.labels.index("结束回合"));hands.add(tuple(x[0] for x in c.frame()["state"]["hand"]))
 print(len(orders),len(hands),delta)
 assert len(hands)>1 and delta==0
finally:c.env.close()

