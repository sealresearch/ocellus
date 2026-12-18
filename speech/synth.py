"""synthetic spoken requests with word labels. word = (text, role, start-of-step action or None)"""
import json,os,random,re
ACT=["click","double","right","hold","hover","drag","down","up","type","key","search","close","wait","do"]; ROLE=["O","T","U","X"]
def cl(s): s=s.lower().replace("’","'"); s=re.sub(r"[^a-z0-9' $%.&-]"," ",s); return re.sub(r"\s+"," ",re.sub(r"(?<!\d)\.|\.(?!\d)| - |\s'|'\s"," ",s)).strip(" .-'")
KIND="button button button link tab menu icon field checkbox option dropdown box toggle switch slider image card row panel item".split()
def slots():
    d=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"slots.json"))); N=set(d["N"]);L=set(d["L"]);S=set(d["S"])  # out of the open screen data, see fetch.py
    L|=set(cl(x) for x in """save|cancel|ok|apply|submit|next|back|continue|done|close|settings|preferences|dark mode|bluetooth|wi-fi|airplane mode|notifications|privacy|security|account|profile|log in|sign in|sign up|log out|check out|checkout|add to cart|buy now|order history|contact us|about us|help|support|file|edit|view|insert|format|tools|window|print|export|import|share|copy|paste|cut|undo|redo|rename|delete|new folder|new tab|save as|open|downloads|documents|pictures|desktop|trash|recycle bin|inbox|compose|reply|reply all|forward|send|archive|drafts|play|pause|stop|mute|full screen|subscribe|like|comment|follow|start|restart|shut down|update|install|uninstall|learn more|read more|show more|see all|sort by|filter|filters|price low to high|small|medium|large|red|express shipping|place order|accept all|accept all cookies|reject all|agree|i agree|terms and conditions|remember me|forgot password|google|chrome|gmail|youtube|spotify|slack|word|excel|notepad|calendar|calculator|maps|photos|camera|messages|germany|france|english|spanish|monday|january|advanced options|general|display|sound|network|zoom in|zoom out|bold|italic|pricing|features|blog|home|dashboard|reports|billing|team|members|invite|create account|get started|try for free|download|upload|refresh|reload|history|bookmarks|extensions|start quiz|skip|finish|yes|no|allow|don't allow|enable logging|auto save|high contrast|confirm""".split("|"))
    return sorted(N),sorted(L),sorted(S)
NAMES,LAB,DESC=None,None,None
W="the a my your this that first second third last latest next old new blue red green big small top bottom left right".split()
FILL=["um","uh","er","like","okay","ok","so","well","hmm","you know","right","now","just","basically","alright"]
PRE=["","","","","","","please","can you","could you","could you please","can you please","would you","i want to","i want you to","i need to","i need you to","i'd like to","i would like you to","let's","go ahead and","hey","hey can you","hey computer","computer","now","okay now","okay so","first","next","go and","help me","i'm trying to","you should","just","quickly","alright","let me"]
SUF=["","","","","","","","please","for me","thanks","thank you","now","okay","right now","if you can","real quick"]
CON=["then","and then","and","and","then","after that","next","","and after that","then please","and next","once that's done","when that's done","and also","also","followed by","and finally","finally","now","okay then","and now","afterwards","before you","plus"]
VB=dict(click="click|click|click|click on|click on|press|press on|tap|tap on|hit|select|choose|pick|push|open|open|open up|go to|go to|switch to|navigate to|check|tick|toggle|turn on|turn off|enable|disable|uncheck|untick|expand|left click|left click on|hit on|launch|visit|activate|switch on|switch off|jump to|go into|bring up|click into|select|choose|pick|head to|start up|go for|click over on|mark|view|show me|find and click|look for and click".split("|"),double="double click|double click on|double-click|double tap|double tap on|click twice on|double click into".split("|"),right="right click|right click on|right-click|right click over|secondary click|secondary click on|use the right mouse button on".split("|"),hold="hold|hold down|press and hold|click and hold|long press|long press on|keep holding".split("|"),hover="hover over|hover on|hover|move the mouse to|move the cursor to|move the pointer to|mouse over|point at|move the mouse over|put the cursor on|bring the mouse to|rest the mouse on".split("|"),close="close|close|close down|dismiss|exit|get rid of|close out of".split("|"))
def ch(r,x): return x[int(r.random()*len(x))]
TRICK="i agree to the terms|i agree to the terms and conditions|i am not a robot|i have read the terms|i accept|i already have an account|i forgot my password|send me offers|send me updates|keep me signed in|make it full screen|get directions|add to bag|save image as|order details|the latest order|to do|on this day|for you|drag race|click here|type here|press kit|scroll lock|open source|search results|right now|double feature|close friends|move money|hold music|enter your email|select all|drop off|wait list|next steps|copy that|pick up in store|press release|start typing|save and exit|save and close|cut and paste|black and white|terms and privacy|find and replace|drag and drop|click and collect|search and filter|then and now|up next|type a message|write a comment|hit list|go premium|right click menu|view and edit|log in and continue".split("|")
FILEN="budget report notes invoice photo summary resume schedule draft homework readme presentation contract taxes list".split()
def target(r,short=False):
    q=r.random()
    if r.random()<.07: return ch(r,['the ','the ','my ','that '])+ch(r,'old new latest newest oldest recent cheapest best biggest smallest current original blue empty final main correct wrong highlighted selected nearest most recent most expensive'.split()+['most recent','most expensive'])+' '+ch(r,[ch(r,LAB),ch(r,NAMES),'order','draft','folder','version','message','file','one','email','post','result','entry','invoice','product','song','video'])
    if r.random()<.05: return ch(r,["","the ","the "])+ch(r,TRICK)+ch(r,[""," "+ch(r,KIND)," "+ch(r,KIND)])
    if r.random()<.04: return ch(r,["","the ","the file "])+ch(r,FILEN)+ch(r,[""," "+ch(r,NUM)," final"])+" dot "+ch(r,["pdf","xlsx","txt","doc","docx","png","jpg","csv","zip"])
    if not short and r.random()<.02: return "the "+ch(r,KIND)+" "+ch(r,["to the right of","to the left of","next to","under","above","below"])+" "+ch(r,TRICK)
    if q<.34: t=ch(r,LAB)
    elif q<.5: t=ch(r,["the ","the ",""])+ch(r,LAB)+" "+ch(r,KIND)
    elif q<.72: t=ch(r,["the ","the ","","that "])+ch(r,NAMES)
    elif q<.77 and not short: t="the "+re.sub("^the ","",ch(r,DESC))
    elif q<.84: t="the "+ch(r,"first second third fourth fifth last latest next previous top bottom middle other".split())+" "+ch(r,"option result link item product card image video row message email file picture button one post tab entry article icon".split())
    elif q<.89: t="the "+ch(r,"blue red green big small grey black white yellow round little orange purple hamburger three-dot search close profile help gear".split())+" "+ch(r,KIND+["car","circle","arrow","star"])
    elif q<.93: t="the "+ch(r,KIND)+" "+ch(r,["that says","labeled","labelled","called","named","saying","with the text","marked"])+" "+ch(r,LAB)
    else: t=ch(r,["the x","the arrow","the cross","the plus sign","the plus","the gear","the three dots","the magnifying glass","the bell","the heart","my name","my account","my profile","the picture","the search box","the search bar","the search field","the address bar","everything","the pop up","the popup","the dialog","the first one"])
    if not short and r.random()<.14: t+=" "+ch(r,["in the top right corner","in the top left","at the bottom","at the top","on the left","on the right","on the right side","in the sidebar","in the menu","in the toolbar","next to "+ch(r,LAB),"under "+ch(r,LAB),"below "+ch(r,LAB),"to the right of "+ch(r,LAB),"to the left of the "+ch(r,LAB),"above "+ch(r,LAB),"in the "+ch(r,LAB)+" panel","in the middle","from the top","from the list","from the bottom","of the page","of the screen","of the list","at the top of the page","for "+ch(r,LAB)])
    return t
FN="john sarah alex maria sam emma david anna peter lisa mike julia tom kate james linda".split(); LN="smith jones brown miller garcia lee wilson johnson baker".split()
NUM="zero one two three four five six seven eight nine ten twelve fifteen twenty thirty fifty hundred".split()
SENT="hello world|hello|good morning|thank you for your help|thanks for the update|see you tomorrow|i'll be there at five|meeting at noon|happy birthday|can we talk later|please send me the report|the order has not arrived|looking forward to it|hi {n}|dear {n}|hi {n} how are you|my name is {n}|let me know if that works|rustic bread|project alpha|quarterly report|new york|san francisco|london|paris|berlin|pasta recipes|cheap flights to rome|wireless headphones|running shoes size ten|best pizza near me|weather in boston|how to tie a tie|red dress|laptop stand|mechanical keyboards|used cars|birthday gift ideas|jazz music|lord of the rings|python tutorial|machine learning|coffee shops nearby|vegan dinner ideas|office chair|blue jeans|the great gatsby|funny cat videos|hotels in madrid|no thanks|on my way|call me back|i am running late|it works great|five stars|very good product".split("|")
THINGS="hotels|flights|running shoes|laptops|a used bike|restaurants|headphones|jobs|apartments|dresses|office chairs|recipes|concert tickets|phone cases|tents|books|cameras|coffee makers|toys|tutorials|the weather|train times|news".split("|")
QUAL="under {m} dollars|near {p}|near me|in {p}|for men|for women|for kids|with free shipping|with free parking|to {p}|from {p}|by {n}|for beginners|on sale|with good reviews|less than {m} dollars|for a birthday|next to {p}|about {p}|below {m} euros|open now|this weekend|for my mom|without sugar|like this one".split("|")
PL="rome|new york|the airport|the beach|boston|paris|the city center|amsterdam|the station|central park|london|japan".split("|")
def query(r):
    if r.random()<.2: return "how to "+ch(r,["fix a bike","bake bread","tie a tie","learn guitar","change a tire","cook rice","delete an account","draw a cat","clean a laptop","get to the airport"])
    return (ch(r,["","","best ","cheap ","new ","the best ","used "])+ch(r,THINGS)+"".join(" "+ch(r,QUAL) for _ in range(r.randrange(0,3)))).replace("{m}",ch(r,["fifty","one hundred","two hundred","one thousand","ten","five hundred"])).replace("{p}",ch(r,PL)).replace("{n}",ch(r,FN)).replace("the best the ","the ")
def text(r):
    q=r.random(); n=ch(r,FN)
    if r.random()<.05: return ch(r,"i will be there|i agree with you|sounds good|great work|i can't make it|i love it|regards|dear customer|i'll call you|well done|yes please|hunter two|blue monkey seven|see attached|got it thanks|central station|main street twelve|see you at eight".split("|"))
    if q<.5: return ch(r,SENT).replace("{n}",n)
    if q<.6: return n+ch(r,[""," "+ch(r,LN)," dot "+ch(r,LN)])+" at "+ch(r,["example","gmail","outlook","company","yahoo"])+" dot "+ch(r,["com","org","net"])
    if q<.68: return n+ch(r,[""," "+ch(r,LN)])
    if q<.78: return " ".join(ch(r,NUM) for _ in range(r.randrange(1,6)))
    if q<.83: return str(r.randrange(1,9999))
    if q<.93: return " ".join((ch(r,DESC)).split()[:r.randrange(1,9)])
    return ch(r,LAB)
LET=list("abcdefghijklmnopqrstuvwxyz")
def keys(r):
    q=r.random()
    if q<.45: return ch(r,"enter enter enter return escape tab delete backspace space|page down|page up|the down arrow|arrow down|up arrow|left arrow|home|end|the enter key|the escape key|f five|f11|the space bar|caps lock|the delete key|print screen".replace(" escape","|escape").replace("enter enter enter return","enter|enter|enter|return").replace(" tab","|tab",1).replace(" delete","|delete",1).replace(" backspace","|backspace").replace("backspace space","backspace|space").split("|"))
    return ch(r,["control","command","ctrl","cmd","alt","shift","control shift","command shift","command option","windows","option","control alt"])+ch(r,[" "," "," "," plus "])+ch(r,LET+["tab","enter","delete","space","left","four","three","f","s","c","v","z","a","t"])
def step(r):
    """-> list of (text, role), action"""
    a=r.choices(["click","do","type","search","key","drag","down","up","double","right","hover","hold","close","wait"],[46,7,14,6,7,6,5,3,4,4,3,2,3,2])[0]; O=lambda t:(t,"O"); T=lambda t:(t,"T"); U=lambda t:(t,"U"); X=lambda t:(t,"X")
    if a in("click","double","right","hold","hover","close"):
        v=ch(r,VB[a]); t=target(r); t=ch(r,["this window","the window","this tab","the tab","this page","this","the app","the popup","the ad","the banner","the program","this one","that window","the dialog","full screen","it"]) if a=="close" and r.random()<.5 else t; p=[O(v),T(t)]
        if a=="click" and r.random()<.02: p=[O(ch(r,["turn","switch"])),T(t),O(ch(r,["on","off"]))]
        if a=="click" and r.random()<.02: p=[O("set"),T(t),O("to on")]
        return p,a
    if a=="close" and 0: pass
    if a=="do":
        s=ch(r,["log in","log me in","log out","log me out","sign in","sign out","sign up","check out","save it","save the file","save","pause the video","pause","play the video","refresh the page","refresh","reload the page","delete it","delete the old "+ch(r,LAB),"remove the last one","cancel the latest order","book it","post it","create a new file","confirm it","save the document","delete the file","delete the "+ch(r,NAMES),"remove the first item","remove "+ch(r,LAB),"add it to the cart","add the first one to my cart","add to cart","go back","go back to the home page","go home","go forward","minimize the window","maximize the window","zoom in","zoom out","mute","unmute the sound","submit it","submit the form","submit","send it","send the message","send","confirm","confirm the order","accept","accept the cookies","agree to the terms","share it","share the post","like the post","like this video","follow "+ch(r,FN),"subscribe","download it","download the file","print it","print","rename it","apply it","apply","undo","undo that","cancel","cancel the order","cancel it","skip the ad","skip","upload a file","create a new folder","create an account","write a review","place the order","buy it","start the game","stop the recording","sort by price","sort by "+ch(r,LAB),"show more","edit the profile","reply to the first message","reply","archive it","mark it as read","copy the link","continue","finish","proceed to checkout"]); return [T(s)],a
    if a=="type":
        x=text(r); v=ch(r,["type","type","type","type in","write","enter","input","put","put in","key in","type out","type the word","type the words","type the text","write down"]); f=target(r,True) if r.random()<.5 else ch(r,["the search box","the search bar","the email field","the name field","the message box","the password field","the subject line","the title","the text box","the comment box","the to field","the body","the address field","the username box","the quantity field","the destination field","the first field","the box"]); q=r.random()
        if r.random()<.07: return [O(ch(r,["reply to","answer","respond to","comment on","reply to"])),U(ch(r,["the last message","the first email","the second email","the email","the latest message",ch(r,FN),"the post","the first comment"])),O(ch(r,["with","saying","and say","and write"])),X(x)],a
        if r.random()<.04: return [O(ch(r,["add","leave","write","post"])),U(ch(r,["a comment","a note","a review","a message","a title","a caption"])),O(ch(r,["saying","that says","with","with the text"])),X(x)],a
        if r.random()<.05: return [O(ch(r,["enter","type","use","type in","put in"])),U(ch(r,["my password","my email","my name","my username","the password","the code","my address","the name","the pin"])),X(x)],a
        if r.random()<.06: f2=ch(r,["email","full name","name","the last box","the second field","subject","the city field","phone number","the body"]); return [O(v),X(x),O("in"),U(ch(r,["first name","username","the first box","the to field","title","full name","the name field"])),O("and"),("\x00"+text(r),"X"),O("in"),U(f2)],a
        if q<.42: return [O(v),X(x)],a
        if q<.68: return [O(v),X(x),O(ch(r,["in","into","in","inside","on","under","for","as"])),U(f)],a
        if q<.76: return [O(ch(r,["fill in","fill","fill out","populate","complete"])),U(f),O("with"),X(x)],a
        if q<.84: return [O(ch(r,["set","change","update","edit"])),U(f),O("to"),X(x)],a
        if q<.94: return [O(ch(r,["in","into","inside","under"])),U(f),O(ch(r,["type","write","enter","put","type in"])),X(x)],a
        return [O(ch(r,["for","as"])),U(f),O(ch(r,["enter","put","type","use","write"])),X(x)],a
    if a=="search":
        x=query(r) if r.random()<.55 else text(r); v=ch(r,["search for","search for","search","look up","google","google","look for","find me","find","look up","do a search for","run a search for","search up"])
        if r.random()<.2: return [O(v),X(x),O(ch(r,["in","on","using","with"])),U(ch(r,["the search bar","google","youtube","the search box","amazon","the store","wikipedia","the top search field"]))],a
        return [O(v),X(x)],a
    if a=="key":
        k=keys(r); q=r.random()
        if q<.2: return [T(ch(r,["select all","copy it","paste it","copy","paste","undo","save it","close the tab","open a new tab","find"])),O(ch(r,["with","using","by pressing"])),X(k)],a
        return [O(ch(r,["press","press","press","hit","hit","push","press down","use","tap","do a","press the keys","use the shortcut"])),X(k)],a
    if a=="drag":
        s,d=target(r,True),target(r,True); q=r.random()
        if q<.25: return [O(ch(r,["drag","move","slide","set","push"])),T("the "+ch(r,["price","volume","brightness","zoom","size","speed","opacity","distance"])+" slider"),O(ch(r,["to","to","up to","down to"])),U(ch(r,["fifty percent","one hundred dollars","the right","the left","the maximum","the middle","thirty","half","zero","the far right","two hundred","ten","50%","$200","the end"]))],a
        if q<.3: return [O(ch(r,["drag","slide","move"])),T("the "+ch(r,["price","volume","brightness"])+" slider"),U(ch(r,["all the way to the right","all the way to the left","all the way up","to the right","to the left","a bit to the right","down"]))],a
        return [O(ch(r,["drag","drag","drag","drag and drop","move","drop","pull","drag over"])),T(s),O(ch(r,["to","into","onto","on","over to","on top of","in","and drop it on","and drop it into","next to","inside"])),U(d)],a
    if a in("down","up"):
        v=ch(r,[f"scroll {a}",f"scroll {a}",f"scroll {a}",f"page {a}",f"go {a}",f"keep scrolling {a}",f"scroll the page {a}",f"move {a}",f"swipe {a}"]); q=r.random(); f=ch(r,["the "+ch(r,LAB)+" section",ch(r,LAB),ch(r,NAMES),target(r,True)])
        if q<.25: return [O(v)]+([O(ch(r,["a bit","a little","some more","more","further","the page","a lot","one page"]))] if r.random()<.5 else []),a
        if q<.33: return ([O("scroll to"),U("the "+("bottom" if a=="down" else "top"))]+([O("of the page")] if r.random()<.4 else [])),a
        j=ch(r,["until you see","until you find","till you see","until you get to","until you reach","to","to","to find","and find","until","till you find","all the way to","looking for"]); p=[O(v),O(j),U(f)]
        if j=="until": p.append(O(ch(r,["is visible","shows","appears","shows up","is on screen","comes up"])))
        return p,a
    n=ch(r,"one two three four five six ten thirty".split()+["a","a few","5","3","10"]); return [O(ch(r,["wait","wait","wait for","hold on for","pause for","give it","sleep for"])),X(n+" "+("second" if n in("one","a") else "seconds"))]+([O("for it to load")] if r.random()<.1 else []),"wait"
SUB="i|you|he|she|we|they|my mom|my boss|my friend|the kids|everyone|nobody|that guy|the dog|"
def chat(r):
    """small talk built to contain command-like words that are not commands"""
    S=lambda:ch(r,"i|you|he|she|we|they|my mom|my boss|my friend|the kids|everyone|that guy|the neighbor|my brother|it".split("|")); N=lambda:ch(r,"bed|work|school|the store|the gym|the party|dinner|lunch|the game|the movie|the meeting|the car|the house|coffee|the weather|the traffic|vacation|the doctor|the beach|the train|the dog|the door|the window|the phone|my keys|the kitchen|the project|the concert|the bus".split("|")); A=lambda:ch(r,"good|great|bad|late|tired|expensive|funny|nice|cold|hot|boring|crazy|fine|right|wrong|busy|closed|open|ready|amazing|slow|broken|sick|happy".split("|")); W=lambda:ch(r,["today","yesterday","tomorrow","last night","this morning","next week","later","again","soon","now","on monday","","","",""]); T=lambda:ch(r,["yeah","no","well","oh","okay","so","wow","hmm","thanks","sorry","haha","right","honestly","um","","","","","",""])
    V=ch(r,["{s} should go to {n} {w}","{s} went to {n} {w}","{s} want to see {n} {w}","{s} opened {n} {w}","{s} was closing {n} {w}","{n} looks {a}","that looks {a}","that sounds {a}","{s} said {n} was {a}","it's getting {a} {w}","{s} will call you {w}","talk to you {w}","see you {w}","{s} told me about {n} {w}","do you like {n}","did {s} see {n} {w}","how was {n} {w}","what happened to {n}","why is {n} so {a}","when is {n}","where is {n}","who closed {n}","{s} forgot to close {n} {w}","{s} always open {n} too early","{s} can't find {n}","{s} typed the whole thing {w}","{s} dropped {n} {w}","{s} think {n} is {a}","i feel {a} {w}","no problem","of course","you're welcome","i hope {n} is {a}","let me know how {n} goes","{s} picked up {n} {w}","{s} moved to {n} {w}","{s} pressed me about {n}","{s} have to go to {n} {w}","{s} need to go to {n} {w}","{s} was looking for {n} {w}","{s} waited a few minutes for {n}","i don't want to go to {n}","that was a {a} click","the search took a long time","{s} clicked the wrong thing {w}","the button is {a}","this page is {a}","this is {a}","is it {a} {w}","are {s} going to {n} {w}","it was {a}","{s} really like {n}","we are out of time","hold on a second","can you believe {n} is {a}","i wonder if {n} is {a}"])
    import re as _r
    o=T()+" "+_r.sub(r"\{(\w)\}",lambda m:dict(s=S,n=N,a=A,w=W)[m[1]](),V); return o if r.random()<.7 else o+" "+ch(r,["and","but","because",""])+" "+_r.sub(r"\{(\w)\}",lambda m:dict(s=S,n=N,a=A,w=W)[m[1]](),ch(r,["{s} was {a}","{n} is {a}","{s} don't know","it's {a}","{s} liked {n}","i don't care"]))
CHAT="what's the weather today|how are you|thank you|thanks|never mind|give me a second|give me a minute|hang on a second|just a second please|that looks good|okay great|hold on|one moment|i don't know|what does this do|who won the game last night|i was talking to my friend|sorry wrong window|stop|stop it|hello|hi there|good job|that's it|we're done here|let me think|just a minute|no that's wrong|is it working|can you hear me|what time is it|tell me a joke|i think we should go home|the meeting is at three|it was really nice to meet you|yeah|no|perfect|cool|nothing|forget it|wait|that's not what i meant|i'm just thinking out loud|the weather is nice|he said he would call me later|we went to the beach yesterday|my computer is so slow today|this website looks terrible|where did i put my keys|how do i do this|what is this page about".split("|")
def sample(r,maxs=6):
    out=[]; 
    def add(t,role,act=None):
        for i,w in enumerate(t.split()): out.append([w,role,act if i==0 else None])
    if r.random()<.12:
        add(chat(r) if r.random()<.65 else ch(r,CHAT) if r.random()<.6 else ch(r,["the ","i think ","he said ","that was ","we saw ","it's "])+ch(r,DESC),"O"); return fin(out,r)
    if r.random()<.015:  # "click next next next"
        t=ch(r,LAB); add(ch(r,PRE),"O")
        for i in range(r.randrange(2,5)):
            if i==0: add(ch(r,VB["click"][:12]),"O","click"); add(t,"T")
            else: add(t,"T","click")
        return fin(out,r)
    n=r.choices(range(1,maxs+1),[34,27,18,11,6,4])[0]; add(ch(r,PRE),"O"); same=r.random()<.12
    for k in range(n):
        if k and not(same and r.random()<.9): add(ch(r,CON),"O")
        if r.random()<.04: add(ch(r,FILL),"O")
        if n>1 and r.random()<.05: add(ch(r,["first","second","third","step one","step two","please","you can","i want you to","go and","it should"]),"O")
        while 1:
            p,a=step(r)
            if not same or a in("click","do"): break
        if r.random()<.035: # self correction: the first version is dropped
            q,_=step(r) if r.random()<.3 else (p,a)
            for t,_r in q[:2]: add(t if _r=="O" else (target(r,True) if _r in"TU" else text(r)),"O")
            add(ch(r,["no wait","no","wait no","actually no","i mean","sorry i mean","no sorry","scratch that","actually","oops i mean","wait actually","no not that","or rather"]),"O")
            if r.random()<.5 and len(p)>1 and p[0][1]=="O": p=p[1:]
        for i,(t,role) in enumerate(p):
            if t[0]=="\x00": add(t[1:],role,a); continue
            if i and r.random()<.03: add(ch(r,["uh","um","er","like"]),"O")
            add(t,role,a if i==0 else None)
        if a in("click","do","key","double","down","up") and r.random()<.05: add(ch(r,["twice","twice","two times","three times","again","one more time","four times"]),"O")
    add(ch(r,SUF),"O"); return fin(out,r)
def fin(o,r):
    # stutters and dropped small words, as ASR gives them
    q=[]
    for w,role,a in o:
        if r.random()<.006 and a is None and role=="O" and w in("the","on","to","a"): continue
        if r.random()<.008: q.append([w,"O" if role!="X" else role,a]); a=None
        q.append([w,role,a])
    return q
def init():
    global NAMES,LAB,DESC
    NAMES,LAB,DESC=slots()
if __name__=="__main__":
    init(); print(len(NAMES),len(LAB),len(DESC)); r=random.Random(1)
    for _ in range(25): print(" ".join((("<"+a+">") if a else "")+w+("" if x=="O" else "/"+x) for w,x,a in sample(r)))
