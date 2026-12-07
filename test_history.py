from follow import *
# Minimal records from the completed run. Its current_run.save no longer exists.
history={
    3:dict(rooms=[dict(room_type='event')],player_stats=[dict(event_choices=[
        dict(title=dict(key='TABLET_OF_TRUTH.pages.INITIAL.options.SMASH.title'))])]),
    5:dict(rooms=[dict(room_type='shop')],player_stats=[
        dict(cards_gained=[dict(id='CARD.DEFY')],gold_spent=48)]),
}
c=restore();used=defaultdict(list)
try:
    count=0
    for row in map(json.loads,journal.read_text(encoding='utf8').splitlines()):
        i=row['i']
        if i is None:continue
        f=c.frame();floor=f['state']['g'][1]
        predicted=infer(f,history,used[floor])
        if row['actual'] in ('砸碎','买 违逆 (48)') or (floor==5 and row['actual']=='离开'):
            print(floor, f['labels'][i],predicted,i)
            assert predicted==i
            count+=1
        used[floor].append(f['labels'][i]);c.step(i)
    assert count==3
finally:c.env.close()
