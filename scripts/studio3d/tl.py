import json
ids=['hook','brand','ans','deals','lock','reveal','gain','quiz','end'];v=[8.14,2.58,2.75,5.35,1.89,5.37,5.67,3.03,3.96];ex=[.25,.1,.2,.25,3.15,.15,.2,3.35,.75]
t=0;o=[]
for i,(a,b,c) in enumerate(zip(ids,v,ex)):
    lead=.12;e=round((t+lead+b+c)*30)/30;o.append(dict(id=a,start=t,voice=round(t+lead,3),end=e));t=e
json.dump(o,open('timeline.json','w'));print(o[-1]['end'])
