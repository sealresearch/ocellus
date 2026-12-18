"""made-up calendars for pages.py with CAL=1: booking forms with one or two months, date pickers, month and year menus, calendar apps with events, week and year views, times to choose from.
Every day, arrow, menu and event can be asked for by name or by goal ("the last day of May", "to go to July"), and dates and buttons that are not on the screen are asked for as well"""
import calendar,datetime,html
from pages import Page,ORD
H=html.escape
MON="January February March April May June July August September October November December".split()
WD="Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
LOC={"nl":("januari februari maart april mei juni juli augustus september oktober november december".split(),"ma di wo do vr za zo".split()),
     "de":("Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(),"Mo Di Mi Do Fr Sa So".split()),
     "fr":("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),"lu ma me je ve sa di".split())}
EVT=("Team meeting,Standup,Dentist,Lunch with Sam,Gym,Yoga class,Project review,1:1 with Anna,Flight to Berlin,Birthday party,Doctor,Haircut,Book club,Car service,"
     "Deadline,Webinar,Job interview,Parent evening,Concert,Football practice,Call mom,Pay rent,Grocery run,Design review,Sprint planning,Coffee with Lucas,"
     "Piano lesson,Vet appointment,Dinner with Emma,Release day,Swimming,Board meeting,Pick up kids,Train to Paris,Exam,Budget review,Date night,Workshop").split(",")
CALS="Personal,Work,Family,Holidays,Birthdays,Tasks,Sports,School".split(",")
HOL={(1,1):["New Year's Day","the first day of the year","the day after New Year's Eve"],(2,14):["Valentine's Day"],(3,17):["St Patrick's Day"],(10,31):["Halloween"],(12,24):["Christmas Eve","the day before Christmas"],(12,25):["Christmas","Christmas Day"],(12,26):["Boxing Day","the day after Christmas","the second day of Christmas"],(12,31):["New Year's Eve","the last day of the year","the day before New Year"],(7,4):["the fourth of July","Independence Day"],(5,1):["Labour Day"]}
WORD="one two three four five six seven eight nine ten eleven twelve".split()
nth=lambda i:f"{i}{'th' if 10<i%100<14 else {1:'st',2:'nd',3:'rd'}.get(i%10,'th')}"
def add(y,m,k): m=m-1+k; return y+m//12,m%12+1
def hour(h,r): return r.choice([f"{h%12 or 12} {'AM' if h<12 else 'PM'}",f"{h%12 or 12}{'am' if h<12 else 'pm'}",f"{h}:00",f"{h:02d}:00"])
class Cal(Page):
    def make(s):
        s.style(); r=s.r; c1=s.c1
        s.css+=(f".cd{{display:flex;flex-direction:column;align-items:center;justify-content:center;border-radius:{min(s.rad,20) if r.random()<.6 else 99}px;font-variant-numeric:tabular-nums}}"
                f".cd.o{{color:{s.mut};opacity:.6}}.cd.x{{color:{s.mut};opacity:.55;{'text-decoration:line-through' if r.random()<.4 else ''}}}.cd.s{{background:{c1};color:#fff}}"
                f".cd.g{{background:color-mix(in srgb,{c1} 18%,transparent)}}.cd.t{{box-shadow:inset 0 0 0 1.5px {c1};{'font-weight:700' if r.random()<.5 else ''}}}"
                f".ev{{font-size:12px;line-height:17px;padding:0 6px;border-radius:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:1px 2px}}.pr{{font-size:10px;color:{s.mut}}}.pr.lo{{color:#1a8f3a;font-weight:600}}")
        s.now=datetime.date(r.choice([2025,2026,2026,2027]),r.randint(1,12),r.randint(1,28)); s.mon1=r.random()<.65; s.loc=r.choice([None]*10+["nl","de","fr"])
        s.mark=True; s.vis=set(); s.months=set(); s.evts=set(); s.cnt=[0]*32; s.free=s.more=False; s.full=r.choice([0,0,.1,.3,.5])
        b=r.choices([s.book,s.pick,s.app_,s.week,s.year,s.grid,s.times],[5,4,4,1.5,1,1.5,4])[0]()
        s.absent()
        page=f'<div style="height:100vh;position:relative;overflow:hidden">{b}</div>' if r.random()<.72 else f'<div style="height:100vh">{s.frame(b)}</div>'
        return f"<!doctype html><meta charset=utf8><style>{s.css}</style><body>{page}"
    # ---- words ----
    def mn(s,m,short=False):
        n=(LOC[s.loc][0] if s.loc else MON)[m-1]; return (n[:3] if short else n)
    def dnames(s,y,m,d,main=True,role=None,goal=None):
        """ways to ask for one day"""
        r=s.r; w=datetime.date(y,m,d).weekday(); M=MON[m-1]; n=calendar.monthrange(y,m)[1]
        P=[f"{M} {d}",f"{d} {M}",f"{M[:3]} {d}",f"{M} {nth(d)}",f"the {nth(d)} of {M}",f"{M} {d}, {y}",f"{d} {M} {y}"]
        P+=[f"{M[:3]} {nth(d)}",f"{nth(d)} {M}",f"{nth(d)} of {M[:3].lower()}",f"{M.lower()} {d}",f"{d} {M[:3].lower()}",f"{y}-{m:02d}-{d:02d}"]
        if d>12 or d==m or not any((x,d,m) in s.vis for x in range(y-1,y+2)):  # 4/10 only when just one of the two ways to read it is on the screen
            P+=r.sample([f"{d}/{m}",f"{d:02d}/{m:02d}",f"{m}/{d}",f"{m:02d}/{d:02d}/{y}",f"{d}.{m}",f"{d}.{m}.{y}",f"{d:02d}-{m:02d}-{y%100}",f"{d}-{m}-{y}",f"{d:02d}.{m:02d}",f"{d:02d}/{m:02d}/{y}"],4)
        if main and (m,d) in HOL: P+=HOL[m,d]*2
        if main:
            for k,q in (((12,25),"Christmas"),((1,1),"New Year's Day"),((2,14),"Valentine's Day"),((10,31),"Halloween")):
                g=min(((datetime.date(y,m,d)-datetime.date(x,*k)).days for x in (y-1,y,y+1)),key=abs)
                if 0<g<=7: P.append(f"the first {WD[w]} after {q}")
                if -7<=g<0: P.append(f"the last {WD[w]} before {q}")
            if s.cnt[d]==1 and r.random()<.5: P+=[f"{WD[w]} {d}",f"{WD[w][:3]} {d}",f"{WD[w].lower()} {nth(d)}"]
            g=(datetime.date(y,m,d)-s.now).days
            if (s.now.year,s.now.month,s.now.day) in s.vis and s.mark:
                P+={1:["tomorrow","the day after today"],-1:["yesterday","the day before today"],2:["the day after tomorrow"],7:["a week from today","the same day next week"],14:["two weeks from today"],-7:["a week ago","the same day last week"]}.get(g,[])
                if 1<g<=6: P.append(f"the coming {WD[w]}")
            if 1<d<n and r.random()<.2: P+=[f"the day after {M} {d-1}",f"the day before {M} {d+1}"]
        if main: P+=[f"{WD[w]}, {M} {d}",f"{WD[w]} {d} {M}",f"{WD[w][:3]} {d} {M[:3]}",f"the {ORD[(d-1)//7]} {WD[w]} of {M}",f"the {ORD[(d-1)//7]} {WD[w]} in {M}"]
        if d==n: P+=[f"the last day of {M}",f"the end of {M}"]
        if d==1: P+=[f"the first day of {M}",f"the first of {M}"]
        if main and d+7>n: P+=[f"the last {WD[w]} of {M}",f"the last {WD[w]} in {M}"]
        if main and s.cnt[d]==1: P+=[f"the {nth(d)}",f"day {d}",f"{WD[w]} the {nth(d)}"]
        if datetime.date(y,m,d)==s.now and s.mark: P+=["today","today's date","the current date"]
        x=r.sample(P,min(4,len(P))); v=goal or ["to choose","to select","to pick"]
        G=[f"{r.choice(v)} {q}" for q in x[:3]]
        if role: G+=[f"to set the {role} date to {x[-1]}",f"to make {x[0]} the {role} date"]
        return P+G
    def arrow(s,d,p,size=None):
        z=size or s.isz; g=s.I.svg(s.pack,["chevron-left","chevron-back","caret-left","arrow-left","left","angle-left"] if d<0 else ["chevron-right","chevron-forward","caret-right","arrow-right","right","angle-right"],z)
        return s.el("button",p,g or s.r.choice(["‹","<","←"] if d<0 else ["›",">","→"]),'class="ib"',"",f"min-width:{z+12}px;height:{z+12}px;display:flex;align-items:center;justify-content:center")
    def nav(s,y,m,k,unit="month"):
        """arrows of a view that shows k months from (y,m); what each brings into view"""
        r=s.r; py,pm=add(y,m,-1); ny,nm=add(y,m,k); P,N=MON[pm-1],MON[nm-1]
        a=[f"the previous {unit} arrow",f"the arrow to the previous {unit}",f"the previous {unit} button","the left arrow",f"to go to the previous {unit}",f"to go back a {unit}",f"to show the previous {unit}",
           f"to go to {P}",f"to go back to {P}",f"to view {P} dates",f"to see {P}",f"to show {P} {py}",f"to see the dates in {P}"]
        b=[f"the next {unit} arrow",f"the arrow to the next {unit}",f"the next {unit} button","the right arrow",f"to go to the next {unit}",f"to go forward a {unit}",f"to show the next {unit}",
           f"to go to {N}",f"to view {N} dates",f"to see {N}",f"to show {N} {ny}",f"to see the dates in {N}"]
        if k==2: a+=[f"to go to {P}/{MON[m-1]}",f"to view {P} and {MON[m-1]}"]; b+=[f"to go to {MON[add(y,m,1)[1]-1]}/{N}",f"to view {MON[add(y,m,1)[1]-1]} and {N}"]
        return s.arrow(-1,a),s.arrow(1,b)
    # ---- one month ----
    def plan(s,months,other):
        """count the day numbers on the screen first, so that "the 5th" is only used when there is one 5"""
        for y,m in months:
            s.months.add((y,m))
            for w in calendar.Calendar(0 if s.mon1 else 6).monthdatescalendar(y,m):
                for d in w:
                    if d.month==m or other: s.cnt[d.day]+=1; s.vis.add((d.year,d.month,d.day))
    def heads(s,c,style=None):
        r=s.r; st=style or r.choice(["two","one","three"]); L=(LOC[s.loc][1] if s.loc else ["Mo","Tu","We","Th","Fr","Sa","Su"]); L=L if s.mon1 else L[-1:]+L[:-1]
        if st=="one": L=[x[0].upper() for x in L]
        elif st=="three" and not s.loc: L=[x[:3] for x in (WD if s.mon1 else WD[-1:]+WD[:-1])]
        return "".join(f'<div style="width:{c}px;text-align:center;color:{s.mut};font-size:12px;padding:4px 0">{x}</div>' for x in L)
    def month(s,y,m,c,other=False,role=None,price=None,sel=(),rng=None,past=None,title="",left="",right="",goal=None,tall=None):
        r=s.r; h=tall or round(c*r.choice([.8,.9,1])); o=[]; lo=min(price.values()) if price else None; n=calendar.monthrange(y,m)[1]
        D=[datetime.date(y,m,i) for i in range(1,n+1)]; full={d for d in D if past and d>=past and d not in sel and r.random()<s.full}; F=[d for d in D if past and d>=past and d not in full]; many=len(F)<len(D)-1
        for w in calendar.Calendar(0 if s.mon1 else 6).monthdatescalendar(y,m):
            for d in w:
                k=(d.year,d.month,d.day); main=d.month==m
                if not main and not other: o.append(f'<div style="width:{c}px;height:{h}px"></div>'); continue
                cl="cd"+(" o" if not main else "")+(" x" if past and (d<past or d in full and main) else "")+(" s" if d in sel else "")+(" g" if rng and rng[0]<d<rng[1] else "")+(" t" if d==s.now else "")
                P=s.dnames(*k,main=main,role=role if main else None,goal=goal)
                if d in sel: P+=["the selected date","the chosen date"] if len(sel)==1 else ([f"the start date","the first selected date"] if d==min(sel) else ["the end date","the last selected date"])
                if main and many and F and len(F)>1:
                    if d==F[0] and not s.free: P+=["the first available day","the first free day","the earliest date I can pick","to pick the earliest date that is still free",f"the first available day in {MON[m-1]}","to choose the first available date"]
                    if d==F[-1] and not s.more: P+=["the last available day","the last free day",f"the last available day in {MON[m-1]}","to choose the last available date"]
                inner=str(d.day)
                if price and main and d in price:
                    v=price[d]; inner+=f'<span class="pr{" lo" if v==lo else ""}">{v}</span>'
                    if v==lo: P+=["the cheapest day","the cheapest date","the day with the lowest price","to pick the cheapest day"]
                o.append(s.el("div",P,inner,f'class="{cl}"',str(d.day),f"width:{c}px;height:{h}px;margin:1px 0;font-size:{max(12,min(16,c//2.4))}px"))
        s.free=s.free or len(F)>1
        top=title or f"<b>{s.mn(m)} {y}</b>"
        return f'<div><div class="row" style="justify-content:space-between;height:40px">{left or "<span></span>"}{top}{right or "<span></span>"}</div><div style="display:grid;grid-template-columns:repeat(7,{c}px)">{s.heads(c)}{"".join(o)}</div></div>'
    def title(s,y,m):
        """a month name that can be clicked, or menus for month and year"""
        r=s.r; u=r.random()
        if u<.25: s.has.add("mtitle"); return s.el("button",["the month title",f"the {MON[m-1]} {y} heading","to change the month and year","to open the month picker","to choose a different month",f'"{MON[m-1]} {y}"'],f"<b>{s.mn(m)} {y}</b> ▾",'class="ib"',f"{s.mn(m)} {y}","padding:4px 8px;width:auto")
        if u<.5:
            s.has|={"msel","year"}; dd=lambda p,t,w: s.el("div",p,f"{t} <span style=color:{s.mut}>▾</span>",'class="i"',t,f"display:flex;align-items:center;justify-content:space-between;height:30px;width:{w}px;gap:6px")
            return f'<div class="row" style="gap:6px">{dd(["the month dropdown",f"the {MON[m-1]} dropdown","to choose another month","to change the month","the month menu"],s.mn(m,r.random()<.4),104)}{dd(["the year dropdown",f"the {y} dropdown","to change the year","to choose another year","the year menu"],str(y),76)}</div>'
        return ""
    def foot(s,role=None):
        r=s.r; o=[]
        for t,p in r.sample([("Today",["to go to today","to jump to today","to go to the current date"]),("Clear",["to clear the dates","to remove the selected dates","to reset the dates"]),("Cancel",["to close the calendar","to cancel"]),
                            ("Apply",["to apply the dates","to confirm the dates"]),("Done",["to confirm the dates","to finish choosing dates"]),("OK",["to confirm the date","to accept the date"]),("Reset",["to reset the dates"])],r.randint(0,3)):
            s.has.add(t.lower()); o.append(s.btn(t,r.choice(["b","b2","l"]),extra=p+([f"to save the {role} date"] if role and t in("Apply","Done","OK") else [])))
        return f'<div class="row" style="justify-content:flex-end;margin-top:8px;gap:8px">{"".join(o)}</div>' if o else ""
    def picker(s,y,m,k,c,other,role=None,price=False,sel=(),rng=None,past=None,goal=None):
        r=s.r; s.plan([add(y,m,i) for i in range(k)],other); pv,nx=s.nav(y,m,k); t=s.title(y,m) if k==1 else ""
        pr=None
        if price: pr={datetime.date(*add(y,m,i),d):r.choice(["€","$","£"])+str(r.randint(29,480)) for i in range(k) for d in range(1,calendar.monthrange(*add(y,m,i))[1]+1) if r.random()<.85}; s.has.add("price")
        P=[]
        for i in range(k):
            yy,mm=add(y,m,i); s.more=i<k-1; P.append(s.month(yy,mm,c,other,role,{d:v for d,v in pr.items() if d.month==mm} if pr else None,sel,rng,past,t,pv if i==0 else "",nx if i==k-1 else "",goal))
        ys=""
        if r.random()<.18:
            s.has.add("year"); a=s.arrow(-1,["the previous year arrow","the double arrow to the left","to go to the previous year",f"to go to {y-1}",f"to go to {MON[m-1]} {y-1}"]); b=s.arrow(1,["the next year arrow","the double arrow to the right","to go to the next year",f"to go to {y+1}",f"to go to {MON[m-1]} {y+1}"])
            ys=f'<div class="row" style="justify-content:center;gap:12px;margin-bottom:4px">{a}<small>{y}</small>{b}</div>'
        chips=""
        if r.random()<.25: s.has.add("flex"); chips='<div class="row" style="gap:8px;margin-bottom:8px">'+"".join(s.el("div",[f'the "{t}" option',f"the {t.lower()} chip"]+([f"to search {t[2:]} either side"] if t[0]=="±" else ["to search exact dates"]),t,'class="b2"',t,"height:28px;padding:0 10px;border-radius:14px") for t in ["Exact dates","± 1 day","± 2 days","± 3 days","± 7 days"][:r.randint(3,5)])+"</div>"
        return f'<div class="card" style="display:inline-block;padding:16px;box-shadow:0 6px 28px #0004;border-radius:{min(s.rad+4,18)}px">{chips}{ys}<div class="row" style="align-items:flex-start;gap:{r.choice([24,32,48])}px">{"".join(P)}</div>{s.foot(role)}</div>'
    # ---- screens ----
    def book(s):
        r=s.r; kind=r.choice(["stay","flight","car","table","train"]); F={"stay":(["Where","Check-in","Check-out","Guests"],"check-in","check-out"),"flight":(["From","To","Depart","Return","Passengers"],"departure","return"),
            "car":(["Pick-up location","Pick-up date","Drop-off date"],"pick-up","drop-off"),"table":(["Restaurant","Date","Time","Guests"],"reservation",None),"train":(["From","To","Date","Passengers"],"travel",None)}[kind]
        L,a,b=F; y,m=s.now.year,s.now.month
        if r.random()<.4: y,m=add(y,m,r.randint(0,5))
        k=2 if b and r.random()<.65 else 1; nd=calendar.monthrange(y,m)[1]
        st=datetime.date(y,m,r.randint(max(1,s.now.day if (y,m)==(s.now.year,s.now.month) else 1),nd)) if r.random()<.6 else None
        en=st+datetime.timedelta(r.randint(1,12)) if st and b and r.random()<.7 else None
        if en and (en.year,en.month) not in [add(y,m,i) for i in range(k)]: en=None
        sel=tuple(x for x in (st,en) if x); fmt=lambda d: r.choice([f"{WD[d.weekday()][:3]}, {d.day} {MON[d.month-1][:3]}",f"{d.day}/{d.month}/{d.year}",f"{MON[d.month-1][:3]} {d.day}",f"{d.year}-{d.month:02d}-{d.day:02d}"])
        f=[]; isd=lambda l: "date" in l.lower() or l in("Check-in","Check-out","Depart","Return"); dl=[l for l in L if isd(l)]
        for l in L:
            if isd(l):
                rl=a if l==dl[0] else b; v=(sel[0] if sel else None) if rl==a else (sel[1] if len(sel)>1 else None)
                p=[f"the {l.lower()} field",f'the "{l}" field',f"the {rl} date field",f"to change the {rl} date",f"to open the calendar for the {rl} date",f"the {l.lower()} box",f"to select the {rl} date",f"to choose a {rl} date",f"to specify a {rl} date",f"to set the {rl} date",f"to open the calendar to pick the {rl} date"]+({"check-in":["to choose when I arrive"],"check-out":["to choose when I leave"],"departure":["to choose when to fly out"],"return":["to choose when to fly back","to say when I come back"]}.get(rl,[]))
                f.append(s.el("div",p,f'<small>{l}</small><div>{fmt(v) if v else r.choice(["Add date","Select date","dd/mm/yyyy","Any date"])}</div>','class="i"',l,"display:flex;flex-direction:column;justify-content:center;height:52px;min-width:140px;padding:2px 12px"))
            else: f.append(s.el("div",[f"the {l.lower()} field",f'the "{l}" field',f"to enter the {l.lower()}",f"the {l.lower()} box"]+{"Guests":["to change the number of guests","to choose how many people","to add a guest"],"Passengers":["to change the number of passengers","to choose how many people travel","to add a passenger"],"From":["to choose where I leave from","to change the departure city"],"To":["to choose where I want to go","to change the destination"],"Where":["to choose a destination","to enter where I want to stay"],"Time":["to choose a time","to change the time"],"Restaurant":["to choose another restaurant"],"Pick-up location":["to choose where to pick up the car"]}.get(l,[]),f'<small>{l}</small><div>{r.choice(["2 adults","1 adult","2 adults, 1 child","4 guests"] if l in("Guests","Passengers") else ["Trattoria Roma","Sushi Bar Ken","Le Petit Bistro"] if l=="Restaurant" else ["19:30","20:00","12:15"] if l=="Time" else ["Amsterdam","Berlin","Lisbon","Paris","Rome","London","New York","Tokyo",""])}</div>','class="i"',l,"display:flex;flex-direction:column;justify-content:center;height:52px;min-width:130px;padding:2px 12px"))
        go=s.btn(r.choice(["Search","Find","Search flights" if kind=="flight" else "Search","Book now"]),"b",extra=["to search",f"to search for {kind}s" if kind!="table" else "to find a table"])
        pk=s.picker(y,m,k,r.choice([34,38,40,44]),k==1 and r.random()<.5,b if b and len(sel)==1 and r.random()<.7 else a,kind=="flight" and r.random()<.5,sel,(st,en) if en else None,s.now if r.random()<.5 else None,
                    ["to choose","to select","to pick",f"to {'check in' if kind=='stay' else 'fly' if kind=='flight' else 'book'} on"])
        hero=r.choice({"stay":["Find your next stay","Where to next?","Book a hotel"],"flight":["Search cheap flights","Plan your trip","Where do you want to fly?"],"car":["Rent a car","Car hire"],"table":["Book a table","Reserve a table"],"train":["Travel by train","Train tickets"]}[kind])
        return s.header()+f'<div style="padding:{r.randint(16,40)}px {r.choice([24,60,120])}px"><h1>{hero}</h1><div class="row" style="flex-wrap:wrap;gap:8px;margin:12px 0">{"".join(f)}{go}</div><div style="margin-left:{r.randint(0,260)}px">{pk}</div></div>'
    def pick(s):
        r=s.r; y,m=s.now.year,s.now.month
        if r.random()<.5: y,m=add(y,m,r.randint(-24,12))
        lab=r.choice(["Date of birth","Start date","Delivery date","Appointment","Due date","End date","Event date","Pick a date"]); role={"Date of birth":"birth","Start date":"start","Delivery date":"delivery","Appointment":"appointment","Due date":"due","End date":"end","Event date":"event"}.get(lab) if r.random()<.5 else None
        sel=(datetime.date(y,m,r.randint(1,calendar.monthrange(y,m)[1])),) if r.random()<.6 else ()
        if r.random()<.35:  # a dialog in the middle of a dimmed screen
            o=r.random()<.4; s.plan([(y,m)],o); pv,nx=s.nav(y,m,1); c=r.choice([36,40,44])
            d=sel[0] if sel else s.now; tt=s.title(y,m) or f"<b>{s.mn(m)} {y}</b>"
            g=s.month(y,m,c,o,role=role,sel=sel,title=tt,right=f'<div class="row" style="gap:2px">{pv}{nx}</div>')
            head=f'<div style="background:{s.c1};color:#fff;padding:16px 20px;margin:-16px -16px 12px"><small style="color:#fffc">{r.choice(["SELECT DATE","Select date",lab])}</small><h2>{WD[d.weekday()][:3]}, {MON[d.month-1][:3]} {d.day}</h2></div>' if r.random()<.6 else f"<h3>{lab}</h3>"
            return f'<div style="position:absolute;inset:0;background:{s.bg};filter:blur(2px)"></div><div style="position:absolute;inset:0;background:#0007"></div><div class="card" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);padding:16px;border-radius:{min(s.rad+6,24)}px">{head}{g}{s.foot(role)}</div>'
        pk=s.picker(y,m,1,r.choice([32,36,40]),r.random()<.55,role,False,sel,None,None)
        fld=s.el("div",[f"the {lab.lower()} field",f'the "{lab}" field',"the date field",f"to change the {lab.lower()}",f"to enter the {lab.lower()}",f"to select the {lab.lower()}",f"to specify the {lab.lower()}"],f"{sel[0].day:02d}/{sel[0].month:02d}/{sel[0].year}" if sel else "dd/mm/yyyy",'class="i"',lab,"display:flex;align-items:center;height:36px;width:200px")
        side=r.choice([s.form,s.text,s.switches])() if r.random()<.5 else ""
        return s.header()+f'<div style="padding:24px {r.choice([24,60,140])}px"><h2>{r.choice(["Book an appointment","Your details","Schedule a delivery","New task","Create event","Settings"])}</h2><div class="row" style="align-items:flex-start;gap:40px"><div><label>{lab}</label><div style="margin:6px 0">{fld}</div>{pk}</div><div>{side}</div></div></div>'
    def app_(s):
        r=s.r; y,m=s.now.year,s.now.month
        if r.random()<.4: y,m=add(y,m,r.randint(-3,3))
        s.plan([(y,m)],True); pv,nx=s.nav(y,m,1); s.has|={"today","view","create"}
        today=s.btn("Today","b2",extra=["to go to today","to jump to today","to go back to the current month"])
        V=["Day","Week","Month","Year"]+(["Agenda"] if r.random()<.3 else []); cur="Month"
        if r.random()<.5: view='<div class="row" style="gap:0">'+"".join(s.el("button",[f'the "{v}" button',f"the {v.lower()} view button",f"to switch to {v.lower()} view",f"to show the {v.lower()} view"]+([f"to see the whole year"] if v=="Year" else [f"to see one day"] if v=="Day" else []),v,f'class="{"b" if v==cur else "b2"}"',v,"border-radius:0;height:32px") for v in V)+"</div>"
        else: view=s.el("div",["the view dropdown","the view menu","to change the view",'the "Month" dropdown',"to switch to week view"],"Month ▾",'class="b2"',"Month","height:32px")
        top=f'<div class="row" style="padding:8px 16px;border-bottom:1px solid {s.line};gap:14px">{s.sign("menu")}<b style="font-size:20px">{r.choice(["Calendar","Agenda","Planner","Schedule"])}</b>{today}<div class="row" style="gap:2px">{pv}{nx}</div><h2 style="margin:0">{s.mn(m)} {y}</h2><span style="flex:1"></span>{s.sign("search")}{s.sign("settings")}{view}</div>'
        cr=s.btn("Create","b",icon="plus",extra=["to create an event","to add a new event","to make a new appointment","the new event button"])
        mini=""
        if r.random()<.6:
            ws=calendar.Calendar(0 if s.mon1 else 6).monthdatescalendar(y,m)
            mini=f'<div style="display:grid;grid-template-columns:repeat(7,26px);margin:14px 0;font-size:11px">'+"".join(s.el("div",[f"{MON[d.month-1]} {d.day} in the small calendar",f"the {nth(d.day)} in the mini calendar"],str(d.day),f'class="cd{" o" if d.month!=m else ""}"',"","width:26px;height:22px") for w in ws for d in w)+"</div>"
        cals="".join(s.check(x) for x in r.sample(CALS,r.randint(2,5)))
        side=f'<div style="width:{r.randint(200,250)}px;flex:none;padding:14px;border-right:1px solid {s.line}">{cr}{mini}<b>{r.choice(["My calendars","Calendars"])}</b>{cals}</div>' if r.random()<.75 else ""
        ws=calendar.Calendar(0 if s.mon1 else 6).monthdatescalendar(y,m); T=r.sample(EVT,min(len(EVT),r.randint(6,22))); cells=[]
        for w in ws:
            for d in w:
                n=0 if not T or r.random()<.5 else r.choice([1,1,1,2,2,3,4,5]); E=[T.pop() for _ in range(min(n,len(T)))]; o=s.el("div",s.dnames(d.year,d.month,d.day,d.month==m,goal=["to open","to see the events of","to add an event on"]),str(d.day),f'class="cd{" o" if d.month!=m else ""}{" s" if d==s.now else ""}"',str(d.day),"width:28px;height:24px;margin:2px;font-size:13px")
                M=MON[d.month-1]; shown=E[:3] if len(E)<=3 else E[:2]
                for i,t in enumerate(shown):
                    tm=f"{r.randint(7,19)}:{r.choice(['00','15','30','45'])}" if r.random()<.5 else ""; s.evts.add(t)
                    p=[f'the "{t}" event',f"the {t.lower()} event",t,f"{t} on {M} {d.day}",f"the {ORD[i]} event on {M} {d.day}",f"the {ORD[i]} task on {d.day} {M}",f"the {ORD[i]} item on {M} {nth(d.day)}",f"to open the {t.lower()} event",f"to see the details of {t.lower()}"]
                    if len(E)==1: p+=[f"the event on {M} {d.day}",f"what is planned on {M} {d.day}",f"to see what happens on {M} {d.day}"]+([f"the event on {WD[d.weekday()]} the {nth(d.day)}"] if s.cnt[d.day]==1 else [])
                    if i==len(E)-1 and len(E)>1: p+=[f"the last event on {M} {d.day}"]
                    if tm: p+=[f"the {tm} event on {M} {d.day}",f"the event at {tm} on {M} {d.day}"]
                    o+=s.el("div",p,(f"<b>{tm}</b> " if tm else "")+H(t),'class="ev"',t,f"background:hsl({r.randint(0,359)},70%,{'35%' if s.dark else '85%'});")
                if len(E)>3: k=len(E)-2; o+=s.el("div",[f"the {k} more link",f'"+{k} more"',f"to see {k} more events on {M} {d.day}",f"to show all events of {M} {d.day}"],f"+{k} more",'class="l" style="font-size:12px;padding:0 6px"',f"+{k} more")
                cells.append(f'<div style="border-right:1px solid {s.line};border-bottom:1px solid {s.line};overflow:hidden;min-width:0">{o}</div>')
        hd="".join(f'<div style="text-align:center;color:{s.mut};font-size:12px;padding:6px;border-bottom:1px solid {s.line}">{x}</div>' for x in [(LOC[s.loc][1] if s.loc else [w[:3].upper() for w in WD])[i] for i in (range(7) if s.mon1 else [6,0,1,2,3,4,5])])
        grid=f'<div style="flex:1;display:grid;grid-template-columns:repeat(7,1fr);grid-template-rows:auto repeat({len(ws)},1fr);min-width:0">{hd}{"".join(cells)}</div>'
        return f'<div style="display:flex;flex-direction:column;height:100%">{top}<div style="display:flex;flex:1;min-height:0">{side}{grid}</div></div>'
    def clockn(s,h,q,f):
        """ways to say a time; f: how this screen writes it"""
        r=s.r; H12=h%12 or 12; ap="AM" if h<12 else "PM"; t=f"{h:02d}:{q:02d}" if f==24 else f"{H12}:{q:02d} {ap}"; P=[t,f"{H12}:{q:02d} {ap.lower()}",f"{H12}:{q:02d}{ap.lower()}",f"{h}:{q:02d}",f"the {t} slot",f"the {t} time slot",f"the {t} button",f"to choose {t}",f"to pick {t}",f"to select the {t} slot",f"to reserve {t}",f"to book at {t}"]
        if q==0: P+=[f"{H12} {ap.lower()}",f"{H12}{ap.lower()}",f"{H12} o'clock",f"the {H12}{ap.lower()} slot",f"to choose {H12} {ap.lower()}",WORD[H12-1]+" o'clock"]
        if q==30: P+=[f"half past {WORD[H12-1]}",f"to choose half past {WORD[H12-1]}"]
        if q==15: P.append(f"quarter past {WORD[H12-1]}")
        if q==45: P.append(f"quarter to {WORD[H12%12]}")
        return t,P
    def times(s):
        """a table, doctor, barber or film: choose a day and a time"""
        r=s.r; kind=r.choice(["table","doctor","barber","film","tour"]); f=r.choice([24,24,12]); st={"table":r.choice([17,18]),"doctor":8,"barber":9,"film":13,"tour":10}[kind]; step=r.choice([15,30,30,60]); n=r.randint(5,18); T=[divmod(st*60+i*step,60) for i in range(n)]; T=[x for x in T if x[0]<24]
        off={i for i in range(len(T)) if r.random()<r.choice([0,.2,.5])}; F=[i for i in range(len(T)) if i not in off]; on=r.choice(F) if F and r.random()<.35 else None; z=r.choice([70,84,96]); o=""
        what={"table":"table","doctor":"appointment","barber":"appointment","film":"show","tour":"tour"}[kind]
        for i,(h,q) in enumerate(T):
            t,P=s.clockn(h,q,f)
            if kind=="table": P+=[f"to book a table at {t}",f"to reserve a table for {t}"]
            if F and len(F)>1 and i==F[0]: P+=["the earliest time",f"the earliest {what}","the first available time","to choose the earliest time","the first free slot"]
            if F and len(F)>1 and i==F[-1]: P+=["the latest time",f"the latest {what}","the last available time","to choose the latest time","the last free slot"]
            if i==on: P+=["the selected time","the chosen time"]
            o+=s.el("button",P,t,f'class="{"b" if i==on else "b2"}"',t,f"width:{z}px;min-height:{r.choice([32,36,40]) if i==0 else 36}px;padding:0;{'opacity:.4;text-decoration:line-through' if i in off else ''}")
        for h,q in r.sample([(h,q) for h in range(7,23) for q in (0,15,30,45) if (h,q) not in T],4):  # times that are not offered
            if not any(a%12==h%12 and b==q for a,b in T): t,P=s.clockn(h,q,f); s.no.append(r.choice([f"the {t} slot",f"to choose {t}",t]))
        y,m=s.now.year,s.now.month; u=r.random(); s.has|={"today"}; top=""
        if u<.45:  # a strip of days
            D=[s.now+datetime.timedelta(i) for i in range(r.randint(5,8))]
            for d in D: s.cnt[d.day]+=1; s.vis.add((d.year,d.month,d.day))
            s.months|={(d.year,d.month) for d in D}; k=r.randrange(len(D)); s.mark=r.random()<.5
            top='<div class="row" style="gap:8px;margin:12px 0">'+s.arrow(-1,["the arrow to earlier days","to see earlier days","the left arrow"])+"".join(s.el("div",s.dnames(d.year,d.month,d.day)+[WD[d.weekday()],f"to see the times on {WD[d.weekday()]}"]*(len(D)<8)+(["the selected day"] if i==k else []),f'<small style="color:inherit">{"Today" if s.mark and i==0 else WD[d.weekday()][:3]}</small><b>{d.day}</b><small style="color:inherit">{MON[d.month-1][:3]}</small>',f'class="cd card{" s" if i==k else ""}"',str(d.day),"width:64px;height:72px;font-size:16px") for i,d in enumerate(D))+s.arrow(1,["the arrow to later days","to see later days","the right arrow","to see more days"])+"</div>"
        elif u<.8: s.mark=r.random()<.5; top=s.picker(y,m,1,r.choice([34,38,42]),False,"reservation" if kind=="table" else "appointment",False,(s.now,) if s.mark else (),None,s.now)
        ppl=f'<div class="row" style="gap:8px;margin:12px 0"><span>{r.choice(["Guests","Party size","People"])}</span>{"".join(s.el("button",[f"{i} people" if i>1 else "1 person",f"to choose {i} people" if i>1 else "to book for myself",f"a table for {WORD[i-1]}",f"to book for {WORD[i-1]}",f"the {i} button"],str(i),"class=b2",str(i),"width:40px;min-height:36px;padding:0") for i in range(1,r.randint(5,9)))}</div>' if kind in("table","tour") and r.random()<.6 else ""
        hd={"table":["Book a table","Reserve a table"],"doctor":["Make an appointment","Dr. "+s.person()],"barber":["Book your haircut","Choose a time"],"film":["Choose a showing",s.head()],"tour":["Book a tour","City walk"]}[kind]
        cl=r.choice([3,4,5,6,99]); sl=f'<div style="display:flex;flex-wrap:wrap;gap:8px;width:{min(cl*(z+8)+4,900)}px;margin:10px 0">{o}</div>'; nt=f'<div style="margin:14px 0">{s.field(r.choice(["name","phone","comment","email"]),"top")}</div>' if r.random()<.4 else ""
        go=s.btn(r.choice(["Book now","Confirm","Continue","Next"]),"b",extra=["to confirm the time","to finish the booking"])
        side=r.random()<.4; return s.header()+f'<div style="padding:20px {r.choice([24,60,140])}px"><h1>{H(r.choice(hd))}</h1>{ppl}<div style="display:flex;gap:40px;align-items:flex-start;{"" if side else "flex-direction:column;gap:6px"}"><div>{top}</div><div><h3>{r.choice(["Available times","Choose a time","Time",WD[s.now.weekday()]+" "+str(s.now.day)])}</h3>{sl}</div></div>{nt}{go}</div>'
    def week(s):
        r=s.r; st=s.now-datetime.timedelta((s.now.weekday()+(0 if s.mon1 else 1))%7); D=[st+datetime.timedelta(i) for i in range(7)]; s.has|={"today","view"}
        for d in D: s.cnt[d.day]+=1; s.vis.add((d.year,d.month,d.day))
        s.months|={(d.year,d.month) for d in D}; a,b=D[0],D[-1]
        pv=s.arrow(-1,["the previous week arrow","to go to the previous week","to go back a week","to show last week",f"to see the week of {MON[(a-datetime.timedelta(7)).month-1]} {(a-datetime.timedelta(7)).day}"])
        nx=s.arrow(1,["the next week arrow","to go to the next week","to go forward a week","to show next week",f"to see the week of {MON[(a+datetime.timedelta(7)).month-1]} {(a+datetime.timedelta(7)).day}"])
        today=s.btn("Today","b2",extra=["to go to today","to jump to this week"])
        top=f'<div class="row" style="padding:10px 16px;border-bottom:1px solid {s.line}">{today}{pv}{nx}<h2 style="margin:0">{MON[a.month-1]} {a.day} – {"" if a.month==b.month else MON[b.month-1]+" "}{b.day}, {b.year}</h2></div>'
        h0,h1=r.choice([7,8,9]),r.choice([17,18,19,20]); rows=h1-h0; rh=r.choice([40,48,56]); T=r.sample(EVT,r.randint(3,10)); busy=set(); col=[]
        for j,d in enumerate(D):
            W=WD[d.weekday()]; M=MON[d.month-1]
            hd=s.el("div",[f"{W} {d.day}",f"{W[:3]} {d.day}",W,f"{W}, {M} {d.day}",f"to open {W}",f"to see the day view of {M} {d.day}",f"{M} {d.day}"],f'<small>{W[:3].upper()}</small><div style="font-size:20px">{d.day}</div>','class="cd'+(" s" if d==s.now else "")+'"',str(d.day),"height:54px")
            ev=""
            for t in T[j::7]:
                h=r.randint(h0,h1-2); n=r.choice([1,1,2]); s.evts.add(t)
                if any((j,x) in busy for x in range(h,h+n)): continue
                busy|={(j,x) for x in range(h,h+n)}; hs=hour(h,r)
                ev+=s.el("div",[f'the "{t}" event',t,f"the {t.lower()} event",f"the event at {hs} on {W}",f"{t} on {W}",f"to open the {t.lower()} event"],f"<b>{H(t)}</b><br><small>{hs}</small>",'class="ev"',t,f"position:absolute;left:2px;right:2px;top:{(h-h0)*rh+1}px;height:{n*rh-2}px;white-space:normal;background:hsl({r.randint(0,359)},70%,{'35%' if s.dark else '85%'})")
            sl="".join(s.el("div",[f"{hour(h,r)} on {W}",f"the {hour(h,r)} slot on {W}",f"{W} at {hour(h,r)}",f"to add an event on {W} at {hour(h,r)}",f"to create an event at {hour(h,r)} on {M} {d.day}"],"","","",f"position:absolute;left:0;right:0;top:{(h-h0)*rh}px;height:{rh}px;border-bottom:1px solid {s.line}") for h in range(h0,h1) if (j,h) not in busy)
            col.append(f'<div style="flex:1;min-width:0;border-left:1px solid {s.line}">{hd}<div style="position:relative;height:{rows*rh}px">{sl}{ev}</div></div>')
        lab=f'<div style="width:56px;flex:none;padding-top:54px">'+"".join(f'<div style="height:{rh}px;font-size:11px;color:{s.mut};text-align:right;padding-right:6px">{hour(h,r)}</div>' for h in range(h0,h1))+"</div>"
        return f'<div style="display:flex;flex-direction:column;height:100%">{top}<div style="display:flex;flex:1;min-height:0;overflow:hidden">{lab}{"".join(col)}</div></div>'
    def year(s):
        r=s.r; y=s.now.year; s.plan([(y,m) for m in range(1,13)],False); s.has.add("year")
        pv=s.arrow(-1,["the previous year arrow",f"to go to {y-1}","to go to the previous year",f"to show {y-1}","to go back a year"]); nx=s.arrow(1,["the next year arrow",f"to go to {y+1}","to go to the next year",f"to show {y+1}","to go forward a year"])
        c=r.choice([22,24,26]); M=[]
        for m in range(1,13):
            t=s.el("div",[MON[m-1],f"the {MON[m-1]} title",f"to open {MON[m-1]}",f"to view {MON[m-1]} dates",f"to go to {MON[m-1]}",f"to see {MON[m-1]} {y}",f"the name {MON[m-1]}"],f"<b>{s.mn(m)}</b>","",s.mn(m),"padding:2px 4px")
            M.append(s.month(y,m,c,False,title=t,tall=c-4))
        cols=r.choice([3,4,6])
        return f'<div style="padding:12px 24px;height:100%;overflow:hidden"><div class="row" style="gap:10px">{pv}<h1 style="margin:0">{y}</h1>{nx}</div><div style="display:grid;grid-template-columns:repeat({cols},auto);gap:6px 28px;font-size:11px">{"".join(M)}</div></div>'
    def grid(s):
        r=s.r; y=s.now.year; s.has.add("year")
        if r.random()<.6:
            pv=s.arrow(-1,["the previous year arrow",f"to go to {y-1}","to go to the previous year"]); nx=s.arrow(1,["the next year arrow",f"to go to {y+1}","to go to the next year"])
            B="".join(s.el("button",[MON[m-1],f'"{MON[m-1][:3]}"',f"to choose {MON[m-1]}",f"to pick {MON[m-1]}",f"to view {MON[m-1]} dates",f"to go to {MON[m-1]} {y}",f"the {MON[m-1]} button"],s.mn(m,r.random()<.6),f'class="{"b" if m==s.now.month else "b2"}"',s.mn(m,True),"height:40px") for m in range(1,13))
            for m in range(1,13): s.months.add((y,m))
            hd=f"<b>{y}</b>"
        else:
            a=y-y%12; pv=s.arrow(-1,["the previous years arrow",f"to see the years before {a}","to show earlier years"]); nx=s.arrow(1,["the next years arrow",f"to see the years after {a+11}","to show later years"])
            B="".join(s.el("button",[str(v),f"the year {v}",f"to choose {v}",f"to go to {v}",f"to pick the year {v}"],str(v),f'class="{"b" if v==y else "b2"}"',str(v),"height:40px") for v in range(a,a+12)); hd=f"<b>{a} – {a+11}</b>"
        card=f'<div class="card" style="display:inline-block;padding:16px;box-shadow:0 6px 28px #0004;width:{r.randint(280,360)}px"><div class="row" style="justify-content:space-between">{pv}{hd}{nx}</div><div style="display:grid;grid-template-columns:repeat({r.choice([3,4])},1fr);gap:8px;margin-top:10px">{B}</div>{s.foot()}</div>'
        lab=r.choice(["Expiry date","Birthday","Start month","Billing period","Report month"])
        return s.header()+f'<div style="padding:24px {r.choice([24,60,140])}px"><h2>{r.choice(["Payment","Your profile","Reports","Subscription"])}</h2><label>{lab}</label><div style="margin:8px 0 0">{card}</div></div>'
    # ---- what is not there ----
    def absent(s):
        r=s.r; o=[]
        for _ in range(10):
            y,m=add(s.now.year,s.now.month,r.randint(-14,14)); d=r.randint(1,calendar.monthrange(y,m)[1])
            if any((x,m,d) in s.vis for x in range(y-3,y+4)): continue  # the same day of another year counts as there
            M=MON[m-1]
            if r.random()<.35 and not any((x,d,m) in s.vis for x in range(y-3,y+4)): o.append(r.choice([f"{d}/{m}/{y}",f"{d:02d}.{m:02d}",f"to choose {M} {d}",f"{y}-{m:02d}-{d:02d}",f"to pick {d} {M}"])); continue
            o.append(r.choice([f"{M} {d}",f"the {nth(d)} of {M}",f"{d} {M} {y}",f"{M} {d}, {y}"]))
            if not any(mm==m for _,mm in s.months) and r.random()<.3: o.append(r.choice([f"the last day of {M}",f"the first day of {M}"]))
        for M,n in (("February",30),("February",31),("April",31),("June",31),("September",31),("November",31)):
            if r.random()<.15: o.append(r.choice([f"{M} {n}",f"the {nth(n)} of {M}"]))
        for (m,d),q in HOL.items():
            if not any((x,m,d) in s.vis for x in range(s.now.year-2,s.now.year+3)) and r.random()<.12: o.append(r.choice(q))
        nums=[d for d in range(1,32) if s.cnt[d]==0]
        if nums and r.random()<.6: o.append(f"the {nth(r.choice(nums))}")
        for k,p in (("today",['the "Today" button',"the today button"]),("year",["the year dropdown","the next year arrow","the previous year arrow"]),("apply",["the apply button",'the "Apply" button']),("done",['the "Done" button']),
                    ("clear",["the clear button","the reset dates button"]),("create",["the create button","the new event button"]),("view",["the week view button","the year view button"]),("price",["the cheapest day","the cheapest date"]),
                    ("flex",['the "± 3 days" option',"the flexible dates option"]),("msel",["the month dropdown"]),("mtitle",["the month picker"])):
            if k not in s.has and r.random()<.35: o.append(r.choice(p))
        for t in r.sample(EVT,5):
            if t not in s.evts and r.random()<.5: o.append(r.choice([f'the "{t}" event',f"the {t.lower()} event"]))
        s.no+=o
