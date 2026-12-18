"""what people want to get done, said without naming the button ("to make the text bigger"), for the made-up screens of pages.py;
and more kinds of web page, where plain texts and pictures have names too: shop, product, article, booking steps, log in, news, map, video"""
import html,os,re
H=html.escape
T=lambda t:{k:v.split(";") for k,v in (l.split("|") for l in t.strip().split("\n"))}
# a picture on a button
SG=T("""search|to search;to look something up;to find something
menu|to open the menu;to see the menu;to show the navigation;to expand the menu;to see all the pages of this site
cart|to view the cart;to open the cart;to see what is in my cart;to go to the shopping cart;to check my basket;to review my order;to see the items I want to buy
user|to open my account;to go to my profile;to see my account;to manage my account;to view my profile
bell|to see my notifications;to check the notifications;to read new alerts
settings|to open the settings;to change the settings;to change my preferences;to go to the settings
heart|to add this to my favorites;to like this;to save this to my favorites
trash|to delete this;to throw this away;to remove this
edit|to edit this;to make changes;to change this
home|to go to the home page;to go to the homepage;to go back to the start page;to return home
plus|to add something;to add a new one;to create a new one
minus|to take one away;to remove one
close|to close this;to dismiss this;to get rid of this
share|to share this;to send this to a friend;to share the page
download|to download this;to save this to my computer;to download the file
upload|to upload a file;to add a file from my computer
print|to print this;to print the page;to get a paper copy
save|to save my work;to save this;to save the changes
undo|to undo the last change;to take back the last step;to undo
redo|to redo the last change;to redo
bold|to make the text bold;to make the text thicker
italic|to make the text italic;to slant the text
underline|to underline the text;to put a line under the text
left|to align the text to the left
center|to center the text;to put the text in the middle
bullets|to make a list;to start a bullet list;to add bullet points
link|to insert a link;to add a link;to copy the link
image|to insert a picture;to add a photo;to add an image
clip|to attach a file;to add an attachment
send|to send the message;to send it
mic|to record my voice;to search by voice;to speak instead of typing
camera|to take a photo;to search with a picture
play|to play it;to start playing;to resume the music
pause|to pause it;to pause the music;to stop playing
next|to skip this song;to play the next song;to go to the next track
prev|to play the previous song;to go back a song
shuffle|to play in random order;to shuffle the songs
repeat|to play this again and again;to loop the song
volume|to change the volume;to mute the sound;to turn the sound off
full|to make this full screen;to fill the whole screen;to enlarge the view
star|to mark this as a favorite;to star this
flag|to report this;to flag this
calendar|to open the calendar;to pick a date;to choose a date
clock|to see the history;to see what I did recently
mail|to send an email;to open my mail
phone|to call;to make a phone call;to call them
pin|to see the location;to find a store;to see where it is
lock|to lock this;to make this private
eye|to show the password;to see what I typed
filter|to filter the list;to narrow down the results;to filter the results
sort|to sort the list;to change the order;to sort the results
grid|to see this as a grid;to switch to the grid view
dots|to see more options;to show more actions
dots2|to see more options;to show more actions
help|to get help;to ask for help;to find help
info|to get more information;to learn more about this
refresh|to refresh the page;to reload;to load this again
copy|to copy this;to make a copy
archive|to archive this;to move this to the archive
reply|to reply;to answer this message
moon|to turn on dark mode;to switch to the dark theme;to make the page dark
globe|to change the language;to choose another language;to switch languages
comment|to leave a comment;to read the comments;to add a comment
thumb|to like this;to give a thumbs up
bookmark|to bookmark this;to save this for later
back|to go back;to return to the previous page
zoomin|to zoom in;to make this bigger;to see more detail
zoomout|to zoom out;to make this smaller;to see a larger area
crop|to crop the picture;to cut off the edges of the picture
brush|to paint;to draw on the picture
text|to add text;to type text on the picture""")
TOP=T("""heart|to see my favorites;to open my wishlist;to view my saved items;to see what I saved
pin|to change my location;to find a store near me;to see the store locations
phone|to call customer service;to call them;to see the phone number
mail|to contact them by email;to send them an email""")  # the same pictures at the top of a page
SN=T("""trash|to delete {};to remove {};to get rid of {}
edit|to edit {};to change {};to rename {}
eye|to view {};to look at {};to preview {}
download|to download {};to save {} to my computer
copy|to copy {};to duplicate {};to make a copy of {}
share|to share {};to send {} to someone
star|to mark {} as a favorite;to star {}
archive|to archive {}
heart|to add {} to my favorites;to save {} to my wishlist;to like {}
play|to play {};to listen to {};to start {}
dots|to see more options for {};to see what else can be done with {}
dots2|to see more options for {};to see what else can be done with {}""")
BN=T("""Add to cart|to add {} to the cart;to put {} in my basket;to order {}
Buy now|to buy {};to order {};to buy {} right away
View details|to see more about {};to see the details of {}
Details|to see more about {};to see the details of {}
Edit|to edit {};to change {}
Delete|to delete {};to remove {}
Remove|to remove {};to take {} off the list
View|to view {};to look at {}
Open|to open {}
Approve|to approve {}
Download|to download {}
Pay|to pay {}
Quick view|to take a quick look at {};to preview {}
Choose options|to choose the size of {};to pick a version of {}""")
# a text on a button or link
GO=T("""Save|to save;to save the changes;to keep the changes
Save changes|to save what I changed;to keep the changes
Submit|to submit the form;to send the form;to hand it in
Send|to send it;to send the message
Continue|to continue;to go on;to go to the next step
Next|to continue;to go to the next step;to move on
Back|to go back a step;to return to the previous step
Cancel|to cancel;to stop without saving;to cancel this
Sign in|to sign in;to log in;to log in to my account;to access my account
Log in|to log in;to sign in;to log in to my account;to access my account
Log out|to log out;to sign out;to leave my account
Sign out|to log out;to sign out
Sign up|to sign up;to create an account;to make a new account;to become a member
Create account|to create an account;to sign up;to make a new account
Register|to register;to create an account;to sign up
Subscribe|to subscribe;to get the newsletter;to receive updates by email
Buy now|to buy it;to buy it right away;to purchase this
Add to cart|to add it to the cart;to put it in my basket;to add this to my bag
Checkout|to check out;to pay for my order;to finish my order
Apply|to apply;to apply the changes;to use these settings
Update|to update;to refresh the information
Delete|to delete it;to remove it for good
Download|to download it;to save it to my computer
Upload|to upload a file;to add a file
Get started|to get started;to begin;to start
Learn more|to learn more;to find out more;to get more information
Read more|to read more;to read the rest;to read the full text
Contact us|to contact them;to get in touch;to send them a message;to ask a question
Contact|to contact them;to get in touch;to find the contact details
Book now|to make a booking;to book;to make a reservation
Try for free|to try it for free;to test it without paying
Start free trial|to start a free trial;to try it for free
Request a demo|to ask for a demo;to see a demonstration
View all|to see everything;to see all of them;to see the full list
See details|to see the details;to find out more
Join now|to join;to become a member
Donate|to give money;to make a donation;to support them
Share|to share this;to send this to someone
Export|to export the data;to save this as a file
Import|to import data;to bring in a file
New project|to start a new project;to create a project
Invite|to invite someone;to add people
Edit profile|to change my profile;to update my details
Publish|to publish it;to make it public;to put it online
Preview|to see what it will look like;to preview it
Print|to print this;to get a paper copy
Reset|to start over;to reset everything
Clear all|to clear everything;to remove all filters
Show more|to show more;to see more items
Compare|to compare them;to compare products
Order now|to place an order;to order
Explore|to look around;to explore
Watch video|to watch the video;to play the video
Find a store|to find a store near me;to see where the shops are
Track order|to see where my order is;to follow my package;to track my package
Pay now|to pay;to complete the payment
Confirm|to confirm;to confirm this
Finish|to finish;to complete this
Generate report|to make a report;to create a report
Add user|to add a person;to add a new user
Create invoice|to make an invoice;to write a new invoice
Home|to go to the home page;to go to the homepage;to return to the start page;to go back to the main page
Products|to see the products;to see what they sell;to browse the products
Pricing|to see the prices;to find out what it costs;to see how much it costs
About|to read about the company;to learn more about them;to find out who they are
Blog|to read the blog;to see the blog posts
Services|to see what services they offer;to see the services
Support|to get support;to get help;to contact support
Docs|to read the documentation;to see the docs
Features|to see the features;to see what it can do
Careers|to find a job there;to see the open jobs;to see the vacancies;to work for them
News|to read the news;to see the latest news
Shop|to go to the shop;to start shopping;to go shopping
Store|to go to the store;to open the shop
Women|to shop for women;to see the women's clothes;to see women's items
Men|to shop for men;to see the men's clothes;to see men's items
Kids|to shop for kids;to see the children's clothes;to see items for children
Sale|to see what is on sale;to see the discounted items;to find discounts
Deals|to see the deals;to find a bargain;to see the offers
Brands|to see all brands;to shop by brand
Gallery|to see the photos;to look at the pictures
Events|to see what is going on;to see the upcoming events
Portfolio|to see their work;to see examples of their work
Community|to meet other users;to visit the community
Download|to download it;to get the download
Customers|to see the customers;to see the customer list
Help|to get help;to find answers;to ask for help
FAQ|to see the frequently asked questions;to read common questions;to find answers to common questions
Courses|to see the courses;to find a class
Recipes|to find a recipe;to see the recipes
Weather|to see the weather;to check the forecast
Gifts|to find a present;to find gift ideas
Locations|to see the locations;to find a branch near me
Reviews|to read the reviews;to see what others think
Menu|to see the menu;to see what they serve
Order online|to order online;to order food
Reservations|to make a reservation;to book a table
Team|to see who works there;to meet the team
Press|to see the press releases
Forum|to go to the forum;to talk with other people
Dashboard|to go to the dashboard;to see the overview
Inbox|to read my messages;to go to my inbox;to see new mail
Tasks|to see my tasks;to see my to-do list
Calendar|to open the calendar;to see my appointments
Reports|to see the reports
Analytics|to see the statistics;to see the numbers
Orders|to see my orders;to see the orders
Invoices|to see my invoices;to see the bills
Messages|to read my messages
Settings|to change the settings;to open the settings;to change my preferences
Users|to manage the users;to see all users
Billing|to see my bills;to change my payment details
Drafts|to see my unfinished messages;to find a draft
Sent|to see the mail I sent;to see what I sent
Spam|to see the junk mail
Trash|to see the deleted items;to find something I deleted
Recently played|to see what I listened to
Notifications|to see my notifications;to change the notifications
Privacy|to change my privacy settings
Security|to change my password;to see the security settings
Profile|to see my profile;to change my profile
Shared with me|to see what others shared with me
Privacy policy|to read the privacy policy;to see how my data is used
Terms|to read the terms;to see the terms and conditions
Cookies|to read about the cookies
Accessibility|to read the accessibility statement;to see the accessibility options
Sitemap|to see the site map;to see all pages
Help center|to get help;to go to the help center
Accept all|to accept all cookies;to agree to the cookies
Reject all|to refuse all cookies;to say no to the cookies
Cookie settings|to choose which cookies to allow;to change the cookie settings;to manage the cookies
Manage preferences|to choose which cookies to allow;to change the cookie settings
Accept|to accept;to agree
Decline|to decline;to refuse;to say no
Allow all cookies|to accept all cookies;to allow the cookies
Got it|to close this message;to dismiss the message
No thanks|to say no;to close this offer;to skip this
Forgot password|to reset my password;to get a new password;to recover my password
Forgot your password|to reset my password;to get a new password;to recover my password
Reset password|to reset my password;to get a new password
Create an account|to create an account;to sign up;to register
Need help?|to get help
View cart|to see what is in my cart;to open the cart
Size guide|to find out which size fits;to see the size chart;to check my size
Write a review|to write a review;to give my opinion;to leave a review
Load more|to load more;to see more results;to show more items
Compose|to write a new email;to write an email
New message|to write a new message;to write an email
New email|to write a new email;to write an email""")
CH=T("""Remember me|to stay logged in;to remember my login
Keep me signed in|to stay logged in;to stay signed in
I agree to the terms and conditions|to accept the terms;to agree to the terms and conditions;to agree to the conditions
Accept the privacy policy|to agree to the privacy policy
Subscribe to our newsletter|to get the newsletter;to receive the newsletter
Same as billing address|to use the same address
Gift wrap this order|to have it wrapped as a present
Send me a copy|to get a copy by email
I am not a robot|to prove I am human;to pass the robot check
Free shipping|to see only items with free shipping
In stock only|to hide sold out items;to see only what is in stock
4 stars and up|to see only well rated items
Save this card|to remember my card""")
FG=T("""email|to enter my email address;to type my email;to fill in my email address
password|to enter my password;to type the password
password2|to repeat the password;to type the password again
first|to enter my first name;to type my first name
last|to enter my last name;to fill in my surname
name|to enter my name;to fill in my full name
user|to enter my username;to type my username
phone|to enter my phone number;to leave a phone number
street|to enter my address;to fill in the street
city|to enter the city;to fill in my city
zip|to enter my postal code;to fill in the zip code
company|to enter the company name
job|to enter my job title
birth|to enter my date of birth;to fill in my birthday
website|to enter a website address
subject|to enter the subject;to say what it is about
message|to type a message;to write a message;to write my question
comment|to write a comment;to leave a note
amount|to enter the amount
quantity|to change the quantity;to change how many I want
card|to enter my card number;to fill in the credit card number
expiry|to enter the expiry date of my card
cvc|to enter the security code of my card
coupon|to enter a discount code;to use a coupon;to fill in a promo code
from|to enter where I leave from;to choose the departure city;to enter the starting point
to|to enter where I want to go;to choose the destination;to enter a destination
checkin|to choose the check-in date;to set the arrival date;to specify when I arrive
checkout|to choose the check-out date;to set the departure date;to specify when I leave
title|to enter a title
desc|to write a description;to describe it
country|to choose my country;to select a country;to change the country
language|to change the language;to choose a language;to select another language
size|to choose a size;to pick my size
color|to choose a color;to pick another color
currency|to change the currency;to choose another currency
category|to choose a category;to pick a category
gender|to choose my gender
time|to choose a time;to pick a time;to change the time
min|to set the lowest price;to enter the minimum price
max|to set the highest price;to enter the maximum price""")
# goals that make no sense here, when none of these words is anywhere on the screen
NEG=[(("cart","basket","bag","buy","order"),["to open the shopping cart","to see what is in my basket","to add it to the cart"]),(("language","english","deutsch","nederlands","globe","taal","sprache"),["to change the language","to switch the page to German"]),
 (("log in","sign in","account","profile","login","user","inloggen","anmelden"),["to log in","to sign in to my account"]),(("home","logo","start"),["to go to the homepage"]),(("search","find","magnif","zoek","such"),["to enter a search term","to search"]),
 (("print",),["to print this page"]),(("filter","brand"),["to filter the results","to select a brand"]),(("sort","order"),["to sort the results by price"]),(("font","text size","bigger","text larger"),["to make the text bigger"]),
 (("music","song","play","pause"),["to pause the music","to play the next song"]),(("review","rating","star"),["to read the reviews","to write a review"]),(("password",),["to reset my password"]),(("cookie",),["to accept the cookies","to change the cookie settings"]),
 (("date","calendar","day","month"),["to choose a departure date","to pick a date"]),(("time","clock","slot",":"),["to choose a time slot"]),(("map","location","zoom","pin"),["to zoom in on the map","to change my location"]),(("newsletter","subscribe"),["to subscribe to the newsletter"]),
 (("currency","eur","usd","$","€"),["to change the currency"]),(("dark","theme","moon"),["to switch to dark mode"]),(("share","facebook"),["to share this page"]),(("help","support","faq","question"),["to get help"]),(("photo","picture","image","gallery"),["to see the next picture"])]
BR="Norvik,Halden,Tessera,Brio,Calla,Montero,Ostrava,Pineta,Quill,Ridgeway,Solvang,Tandem,Umbra,Verano,Aldo & Finn,Kestrel,Lindqvist,Marlowe,Oakhurst,Wren".split(",")
COL={"red":"#d22","blue":"#25c","green":"#293","black":"#111","white":"#fff","yellow":"#fc2","pink":"#f8b","brown":"#742","gray":"#888","orange":"#f80","purple":"#72a","beige":"#e3d2b4"}
CITY="Amsterdam,Berlin,Lisbon,Paris,Rome,London,New York,Tokyo,Madrid,Vienna,Oslo,Toronto".split(",")
LANG={"English":"EN","Nederlands":"NL","Deutsch":"DE","Français":"FR","Español":"ES","Italiano":"IT"}; LN2={"Nederlands":"Dutch","Deutsch":"German","Français":"French","Español":"Spanish","Italiano":"Italian","English":"English"}
CAT="Shoes,Jackets,Bags,Furniture,Lighting,Kitchen,Garden,Toys,Headphones,Laptops,Cameras,Bikes,Watches,Dresses,Plants,Books,Sports,Beauty".split(",")
TOPIC="Politics,World,Economy,Sport,Culture,Technology,Science,Health,Travel,Opinion,Food,Climate,Local,Education".split(",")
CHAN="Bike Garage,Daily Kitchen,Studio North,Quiet Woods,Learn It Fast,Pixel Lab,Garden Hour,Travel Notes,Tiny Workshop,Night Radio".split(",")
def go(x):
    """ways to ask for the page behind a link"""
    l=x.lower(); return GO.get(x,[])+[f"to go to {l}",f"to see the {l} page",f"to open the {l} page",f"to go to the {l} section"]
def big(st=""): return f"display:inline-flex;align-items:center;justify-content:center;{st}"
class Web:
    """page parts and whole pages on top of Page in pages.py"""
    mix=[float(x) for x in os.environ["MIX"].split(",")] if os.environ.get("MIX") else None  # how often each page of `site` is made
    def tx(s,p,t,st="",tag="span"):
        """a plain text that can be asked for"""
        return s.el(tag,[f'"{t}"',f'the text "{t}"',t.lower()]+p,H(t),"",t,st)
    def pict(s,p,st):
        """a picture that can be asked for"""
        return s.el("div",p,s.pic("width:100%;height:100%"),"","",st)
    def drop(s,p,t,st=""): return s.el("button",p+[f'the "{t}" dropdown'],f"<span>{H(t)}</span> <span style=opacity:.6>{s.r.choice(['▾','⌄','▼'])}</span>",'class="b2"',t,"gap:8px;"+st)
    def head2(s,t,p=()): return s.tx([f'the heading "{t}"',f"the {t.lower()} heading"]+list(p),t,"width:fit-content","h3")
    def locale(s):
        """language, currency, place and shops at the top of a page"""
        r=s.r; o=[]
        if r.random()<.5:
            x=r.choice(list(LANG)); t=r.choice([x,LANG[x],LANG[x].title()]); s.has.add("globe")
            o.append(s.el("button",["the language menu","the language dropdown","the language selector","the language button","to change the language","to choose another language","to switch the language","to select a different language","to read this site in another language"],(s.svg("globe",15) if r.random()<.5 else "")+f"<span>{t}</span>"+(" ▾" if r.random()<.6 else ""),'class="l row" style="gap:4px"',t))
        if r.random()<.3: x=r.choice(["EUR €","USD $","GBP £","€ EUR","US$"]); o.append(s.el("button",["the currency menu","the currency dropdown","the currency selector","to change the currency","to see the prices in another currency","to pay in another currency"],x+" ▾",'class="l"',x))
        if r.random()<.35: c=r.choice(CITY); t=r.choice([f"Deliver to {c}",c,f"Your store: {c}",f"Near {c}"]); s.has.add("pin"); o.append(s.el("button",["the location button","the location menu","to change my location","to change the location","to set another location","to pick another city","to change where I am",f'"{t}"'],s.svg("pin",15)+f"<span>{t}</span>",'class="l row" style="gap:4px"',t))
        for t,p in r.sample([("Find a store",[]),("Track order",[]),("Help",[]),("Gift cards",["to buy a gift card","to give a gift card"]),("Student discount",["to get a student discount"]),("+31 20 555 0142",["the phone number","to call them","to call customer service"]),("Free returns within 30 days",["the text about returns"])],r.randint(0,3)): o.append(s.el("a",s.lab(t,"link")+GO.get(t,[])+p,t,'class="l"',t))
        r.shuffle(o); return o
    def strip(s):
        """the thin bar above the header"""
        r=s.r; o=s.locale(); a=""
        if r.random()<.4: t=r.choice(["Free shipping on orders over $50","Summer sale: up to 50% off","New: pick up in store","We are hiring!"]); a=s.tx(["the announcement","the message at the top"],t,"font-weight:600")+(s.el("button",["the x of the announcement","to hide the announcement","to close the message at the top","the close button of the announcement"],"✕",'class="ib"',"","padding:4px") if r.random()<.6 else ""); s.has.add("close")
        return f'<div class="row" style="background:{s.soft};padding:4px 24px;justify-content:space-between;font-size:13px;min-height:28px"><div class="row">{a}</div><div class="row" style="gap:18px">{"".join(o)}</div></div>' if o or a else ""
    def crumb(s,X): return '<div class="row" style="gap:8px;margin:8px 0;font-size:13px">'+" / ".join(s.el("a",s.lab(y,"breadcrumb",bare=False)+[f"to go back to {y.lower()}",f"to go back to the {y.lower()} page"],y,"class=l",y) for y in X)+"</div>"
    def stars(s,p,n,st=""): k=s.r.randint(2,5); s.has.add("star"); return s.el("a",p,f'<span style="color:#f5a623">{"★"*k}{"☆"*(5-k)}</span> <span style="color:{s.mut}">({n})</span>',"","",f"white-space:nowrap;{st}")
    def swatch(s,c,p,z,on=False): return s.el("button",p,"","",c,f"width:{z}px;height:{z}px;padding:0;border-radius:{50 if s.rad>3 else 3}%;background:{COL[c]};border:{f'3px solid {s.c1}' if on else f'1px solid {s.mut}'}")
    def group(s,t,body,open_=True):
        """a filter group that opens and closes"""
        l=t.lower(); v="collapse" if open_ else "expand"; return s.el("div",[f"the {l} filter",f'the "{t}" filter',f"to {v} the {l} filter",f"to {'hide' if open_ else 'show'} the {l} options"]+([] if open_ else [f"to filter by {l}",f"to choose a {l}"]),f"<b>{t}</b><span>{('−' if s.plus else '⌃') if open_ else ('+' if s.plus else '⌄')}</span>","class=row",t,f"justify-content:space-between;padding:8px 0;border-top:1px solid {s.line};margin-top:6px")+(body if open_ else "")
    def facets(s):
        r=s.r; s.plus=r.random()<.5; s.has.add("filter"); o=[]; cnt=lambda: f' <span style="color:{s.mut}">({r.randint(1,240)})</span>'
        def tick(t,p): l=t.lower(); return f'<div class="row" style="gap:8px;margin:5px 0">{s.el("input",[f"the {l} checkbox",f"the checkbox next to {l}",f"the box in front of {l}",t,l]+p,"","type=checkbox"+(" checked" if r.random()<.15 else ""),t,f"width:{s.cb}px;height:{s.cb}px;margin:0;flex:none;accent-color:{s.c1}")}<span>{H(t)}{cnt() if s.plus else ""}</span></div>'
        P=[("Brand",lambda:"".join(tick(b,[f"to show only {b}",f"to filter by {b}",f"to select the brand {b}",f"to see products from {b}",f"to choose {b} as the brand"]) for b in r.sample(BR,r.randint(3,7)))+(s.el("a",["the show more link under brand","to see more brands","to show all brands"],"Show more","class=l","") if r.random()<.5 else "")),
           ("Size",lambda:'<div class="row" style="gap:6px;flex-wrap:wrap">'+"".join(s.el("button",[f"size {x}",f"the size {x} button",f"to choose size {x}",f"to filter on size {x}",f"to see what they have in {x}"],x,'class="b2"',x,"min-width:38px;min-height:30px;padding:0 6px") for x in r.choice([["XS","S","M","L","XL","XXL"],[str(x) for x in range(36,46)]]))+"</div>"),
           ("Color",lambda:'<div class="row" style="gap:8px;flex-wrap:wrap">'+"".join(s.swatch(c,[f"the {c} swatch",f"the {c} circle",c,f"to show only {c} items",f"to filter by {c}",f"to see what they have in {c}",f"the color {c}"],22) for c in r.sample(list(COL),r.randint(4,9)))+"</div>"),
           ("Price",lambda:(f'<div class="row" style="gap:6px">{s.el("input",FG["min"]+["the minimum price field","the lowest price box","the field for the minimum price"],"","class=i placeholder=Min","",f"width:76px;height:30px")}–{s.el("input",FG["max"]+["the maximum price field","the highest price box","the field for the maximum price"],"","class=i placeholder=Max","",f"width:76px;height:30px")}</div>' if r.random()<.5 else "".join(s.el("a",[f"${a} to ${b}",f"to see items between ${a} and ${b}",f"to show only items from ${a} to ${b}",f'"${a} – ${b}"'],f"${a} – ${b}","class=l",f"${a} – ${b}","display:block;margin:6px 0;width:fit-content") for a,b in ((0,25),(25,50),(50,100),(100,200))))+(s.slider("Price") if r.random()<.4 else "")),
           ("Rating",lambda:"".join(s.el("a",[f"{n} stars and up",f"to see items with at least {n} stars",f"to show only items rated {n} stars or more",f"the {n} star filter"],f'<span style="color:#f5a623">{"★"*n}{"☆"*(5-n)}</span> & up',"",f"{n} stars","display:block;margin:6px 0;width:fit-content") for n in (4,3,2,1))),
           ("Category",lambda:"".join(s.el("a",s.lab(c,"link","category")+[f"to see {c.lower()}",f"to shop for {c.lower()}",f"to look at the {c.lower()}"],c,"class=l",c,"display:block;margin:6px 0;width:fit-content") for c in r.sample(CAT,r.randint(3,7)))),
           ("Availability",lambda:tick("In stock",["to hide sold out items","to see only what is in stock"])+tick("On sale",["to see only discounted items","to show what is on sale"]))]
        for i,(t,f) in enumerate(r.sample(P,r.randint(3,6))): op=i<4 and r.random()<.75; o.append(s.group(t,f() if op else "",op))
        x=s.el("button",["the clear all button","the clear filters link","to clear the filters","to remove all filters","to reset the filters"],r.choice(["Clear all","Clear filters","Reset"]),"class=l","") if r.random()<.5 else ""
        return f'<div style="width:{r.randint(190,250)}px;flex:none"><div class="row" style="justify-content:space-between"><h3>{r.choice(["Filters","Filter by","Refine"])}</h3>{x}</div>{"".join(o)}</div>'
    def goods(s,n,w):
        """product tiles where picture, name, brand, price and stars all have a name"""
        r=s.r; o=[]; buy=r.choice(["Add to cart","Buy now","Quick view","Choose options",None,None]); ic=r.random()<.5; st=r.random()<.6; br=r.random()<.6; sw=r.random()<.3
        for i,t in enumerate(r.sample(s.THING,n)):
            l=t.lower(); p=r.randint(5,300); pr=f"${p}.{r.choice(['00','99','50'])}"; old=r.random()<.25; b=r.choice(BR); s.has|={"heart"} if ic else set()
            k=[f"the picture of the {l}",f"the photo of the {l}",f"the {l} picture",f"to see the {l}",f"to open the {l} page",f"the {s.ORD[i]} product picture"]
            o.append(f'<div style="width:{w}px;position:relative">{s.pict(k,f"width:{w}px;height:{round(w*s.ar)}px;border-radius:{min(s.rad,12)}px;overflow:hidden")}'+(f'<div style="position:absolute;right:6px;top:6px">{s.sign("heart",t,18)}</div>' if ic else "")+(s.tx([f"the sale label on the {l}",f"the badge on the {l}"],r.choice(["-20%","SALE","-35%"]),"position:absolute;left:6px;top:6px;background:#d22;color:#fff;padding:2px 6px;font-size:12px") if old else "")
                +f'<div style="padding:8px 0">{s.tx([f"the brand of the {l}",f"the brand name above {l}"],b,f"color:{s.mut};font-size:12px;display:block;width:fit-content") if br else ""}{s.el("a",[chr(34)+t+chr(34),l,f"the {l} link",f"the {l}",f"to see more about the {l}",f"the {s.ORD[i]} product",f"to view the {s.ORD[i]} product"],t,"class=t",t,"display:block;width:fit-content")}'
                +(s.stars([f"the rating of the {l}",f"the stars of the {l}",f"to read the reviews of the {l}",f"the reviews of the {l}"],r.randint(2,900),"display:block;width:fit-content;font-size:13px") if st else "")+f'<div class="row" style="gap:8px;margin:4px 0">{s.tx([f"the price of the {l}",f"how much the {l} costs"],pr,"font-weight:700")}{f"<s style=color:{s.mut}>${p*2}.00</s>" if old else ""}</div>'
                +('<div class="row" style="gap:5px;margin:6px 0">'+"".join(s.swatch(c,[f"the {l} in {c}",f"to see the {l} in {c}",f"the {c} circle under the {l}"],16) for c in r.sample(list(COL),3))+"</div>" if sw else "")+(s.btn(buy,"b" if r.random()<.5 else "b2",t) if buy else "")+"</div></div>")
        return o
    def shop(s):
        r=s.r; c=r.choice(CAT); w=r.randint(150,220); n=r.choice([4,6,8,8,12]); G=s.goods(n,w); s.has|={"sort","grid"}; L=[]
        srt=r.choice(["Sort by: Featured","Relevance","Sort by","Most popular","Newest"]); so=["the sort menu","the sort by dropdown","to sort the products","to change the order of the products","to sort by price","to see the cheapest first","to sort the results"]
        if r.random()<.25:  # the sort menu is open
            X=r.sample([("Price: low to high",["to see the cheapest first","to sort from cheap to expensive"]),("Price: high to low",["to see the most expensive first","to sort from expensive to cheap"]),("Newest",["to see the newest first","to sort by date"]),("Best rated",["to see the best rated first","to sort by rating"]),("Name A-Z",["to sort by name","to sort alphabetically"]),("Best selling",["to see the most popular first"])],4)
            L.append(f'<div style="position:relative">{s.drop(so[:5],srt)}<div class="card" style="position:absolute;right:0;top:100%;z-index:5;width:200px;padding:6px 0;box-shadow:0 6px 24px #0004">{"".join(s.el("div",s.lab(t,"option")+p,t,"",t,"padding:8px 14px") for t,p in X)}</div></div>')
        else: L.append(s.drop(so,srt))
        if r.random()<.5: L.append(s.el("button",["the grid view button","the grid icon","to show the products in a grid","to switch to the grid view"],s.svg("grid"),'class="ib"')+s.el("button",["the list view button","the list icon","to show the products as a list","to switch to the list view","to switch to a list"],s.svg("bullets"),'class="ib"'))
        if r.random()<.35: L.append(s.drop(["the items per page menu","to show more products per page","to change how many products are shown"],r.choice(["24 per page","Show 12","48 items"])))
        if r.random()<.3: L.append(s.el("button",["the filters button","the filter button","to filter the products","to open the filters","to narrow down the results"],s.svg("filter",16)+"<span>Filters</span>",'class="b2"',"Filters","gap:6px"))
        chips="" if r.random()<.65 else '<div class="row" style="gap:8px;margin:8px 0">'+"".join(s.el("span",[f"the {x.lower()} chip",f"to remove the {x.lower()} filter",f"the x next to {x.lower()}"],f"{x} ✕",'class="b2"',x,"min-height:26px;padding:0 10px;border-radius:13px;font-size:13px") for x in r.sample(BR[:10]+[k.title() for k in COL],r.randint(1,4)))+"</div>"
        top=f'<div class="row" style="justify-content:space-between;margin:8px 0"><div class="row">{s.tx(["the page title",f"the heading {c.lower()}"],c,"","h1")}{s.tx(["the number of products","how many products there are"],f"{r.randint(20,900)} products",f"color:{s.mut}")}</div><div class="row" style="gap:10px">{"".join(L)}</div></div>'
        end=s.el("button",["the load more button","to load more products","to see more products","to show more results"],"Load more",'class="b2"',"Load more","margin:10px auto") if r.random()<.4 else s.pages()
        side=s.facets() if r.random()<.75 else ""; gr=f'<div style="display:grid;grid-template-columns:repeat(auto-fill,{w}px);gap:{r.randint(12,26)}px">{"".join(G)}</div>'
        return (s.crumb(["Home",r.choice(["Women","Men","Outlet","All products"])]) if r.random()<.6 else "")+top+chips+f'<div style="display:flex;gap:28px;align-items:flex-start">{side}<div style="flex:1;min-width:0">{gr}{end}</div></div>'
    def product(s):
        r=s.r; t=r.choice(s.THING); l=t.lower(); w=r.randint(300,460); n=r.randint(3,6); z=r.randint(48,74); s.has|={"heart","share"}
        th="".join(s.pict([f"the {s.ORD[i]} thumbnail",f"the {s.ORD[i]} small picture",f"to see the {s.ORD[i]} picture",f"to view the {s.ORD[i]} photo"]+(["the last thumbnail"] if i==n-1 else []),f"width:{z}px;height:{z}px;flex:none;{f'outline:2px solid {s.c1}' if i==0 else ''}") for i in range(n))
        ar="".join(s.el("button",p,x,'class="ib"',"",f"position:absolute;{e}:8px;top:46%;background:#fff;color:#222;border-radius:50%;width:34px;height:34px;font-size:20px;line-height:20px") for x,e,p in (("‹","left",["the left arrow on the picture","to see the previous picture","the previous picture button"]),("›","right",["the right arrow on the picture","to see the next picture","the next picture button","to see more pictures"]))) if r.random()<.5 else ""
        main=f'<div style="position:relative;width:{w}px">{s.pict([f"the picture of the {l}","the big picture","the main picture","to enlarge the picture","to zoom in on the product","to see the picture larger"],f"width:{w}px;height:{round(w*s.ar)}px;border-radius:{min(s.rad,14)}px;overflow:hidden")}{ar}</div>'
        gal=f'<div style="display:flex;gap:10px;{"" if r.random()<.5 else "flex-direction:column"}"><div style="display:flex;gap:8px;{"flex-direction:column" if r.random()<.5 else ""}">{th}</div>{main}</div>'
        cs=r.sample(list(COL),r.randint(3,6)); on=r.randrange(len(cs)); sz=r.choice([["XS","S","M","L","XL"],[str(x) for x in range(38,46)],["Small","Medium","Large"],["64 GB","128 GB","256 GB"]]); s.has.add("f:quantity")
        col=f'<div style="margin:12px 0">Color: {cs[on]}<div class="row" style="gap:8px;margin-top:6px">{"".join(s.swatch(c,[f"the {c} swatch",f"the color {c}",f"to choose {c}",f"to pick the color {c}",f"to change the color to {c}",f"the {c} one"],r.randint(24,34),i==on) for i,c in enumerate(cs))}</div></div>' if r.random()<.75 else ""
        siz=f'<div style="margin:12px 0"><div class="row" style="justify-content:space-between;width:300px"><span>Size</span>{s.el("a",s.lab("Size guide","link")+GO["Size guide"],"Size guide","class=l","Size guide")}</div><div class="row" style="gap:8px;margin-top:6px;flex-wrap:wrap">{"".join(s.el("button",[f"size {x}",f"the size {x} button",f"to choose size {x}",f"to select size {x}",f"to order it in size {x}",x],x,"class=b" if i==1 else "class=b2",x,"min-width:44px;padding:0 10px") for i,x in enumerate(sz))}</div></div>' if r.random()<.8 else ""
        qt=f'<div class="row" style="gap:0">{s.el("button",["the minus button","the minus","to decrease the quantity","to order one less","to lower the amount"],"−","class=b2",st="min-width:34px;padding:0")}{s.el("input",["the quantity field","the amount field","to change the quantity","to type how many I want"],"",f"class=i value={r.randint(1,4)}","",f"width:48px;height:{s.h}px;text-align:center")}{s.el("button",["the plus button","the plus","to increase the quantity","to order one more","to raise the amount"],"+","class=b2",st="min-width:34px;padding:0")}</div>' if r.random()<.65 else ""
        b=[s.btn(r.choice(["Add to cart","Buy now"]),"b")]+([s.sign("heart",extra=["to save it for later","to add it to my wishlist","the wishlist button"])] if r.random()<.6 else [])+([s.sign("share")] if r.random()<.4 else [])
        ac="".join(s.el("div",[f"the {x.lower()} section",f'"{x}"',x.lower(),f"to expand the {x.lower()}",f"to read the {x.lower()}",f"to see the {x.lower()}",f"to open the {x.lower()} section"],f"<span>{x}</span><span>{r.choice('+⌄')}</span>","class=row",x,f"justify-content:space-between;padding:{s.gap+5}px 2px;border-top:1px solid {s.line}") for x in r.sample(["Description","Details","Specifications","Materials","Shipping and returns","Care instructions","Size and fit","Warranty","What is in the box"],r.randint(2,5)))
        ex="".join(s.el("a",s.lab(x,"link")+p,x,"class=l",x,"display:block;margin:8px 0;width:fit-content") for x,p in r.sample([("Check store availability",["to see if a store has it","to find out which shop has it"]),("Ask a question",["to ask something about the product"]),("Write a review",GO["Write a review"]),("Compare",["to compare it with other products"]),("Notify me when back in stock",["to get a message when it is available again"]),("Read more",GO["Read more"])],r.randint(0,3)))
        rv=s.stars(["the rating","the stars","to read the reviews","to see what others think of it","to see the reviews","the number of reviews"],r.randint(3,2000)) if r.random()<.8 else ""
        inf=f'<div style="max-width:420px;flex:1">{s.tx(["the brand","the brand name"],r.choice(BR),f"color:{s.mut};display:block;width:fit-content")}{s.tx(["the product name","the title of the product"],t,"width:fit-content","h1")}{rv}<div style="font-size:24px;margin:8px 0">{s.tx(["the price","how much it costs"],f"${r.randint(5,400)}.{r.choice(['99','00'])}")}</div><p>{s.words(8,30)}</p>{col}{siz}<div class="row" style="margin:14px 0">{qt}{"".join(b)}</div>{ex}{ac}</div>'
        more=f'<div style="margin-top:20px">{s.head2(r.choice(["You may also like","Customers also bought","Recently viewed"]))}<div class="row" style="gap:16px;align-items:flex-start">{"".join(s.goods(4,r.randint(140,180)))}</div></div>' if r.random()<.5 else ""
        return s.crumb(["Home",r.choice(CAT)])+f'<div style="display:flex;gap:{r.randint(24,60)}px;align-items:flex-start">{gal}{inf}</div>{more}'
    def prose(s,n,links=True):
        """running text with links and footnotes that can be asked for"""
        r=s.r; o=[]
        for _ in range(n):
            w=s.words(30,70).split(" ")
            if links and s.l2 is None and len(w)>20:
                for i in r.sample(range(2,len(w)-2),r.randint(1,3)):
                    a=r.choice(s.HEAD).lower().split(" ")[-2:]; t=" ".join(a) if r.random()<.5 else r.choice(CITY); w[i]=s.el("a",[f'the link "{t}"',f'the word "{t}" in the text' if " " not in t else f'the words "{t}" in the text',f"the {t} link",f"to read about {t}",f"to go to the page about {t}"],t,"class=l",t)
                if r.random()<.6: s.fn+=1; k=s.fn; w[-1]+=s.el("sup",[f"footnote {k}",f"the footnote {k}",f"reference {k}",f'the "[{k}]" in the text',f"to see footnote {k}",f"to check source {k}",f"to see the source of number {k}"],f"[{k}]",f'style="color:{s.c1}"',f"[{k}]","padding:0 2px;font-size:11px")
            o.append(f'<p style="line-height:1.6">{" ".join(w)}</p>')
        return "".join(o)
    def fontsize(s):
        r=s.r; k=r.choice(["A- A A+","A A A","− +"]); s.has.add("text"); up=["to make the text bigger","to increase the font size","to make the letters larger","to enlarge the text","the bigger text button"]; dn=["to make the text smaller","to decrease the font size","the smaller text button","to make the letters smaller"]; mid=["to set the normal text size","the normal text size button"]
        a=[("A-" if k[1]=="-" else "A" if k[0]=="A" else "−",dn,13),("A",mid,16),("A+" if k[-1]=="+" and k[0]=="A" else "A" if k[0]=="A" else "+",up,20)]
        if k[0]=="−": a=[a[0],a[2]]
        return '<div class="row" style="gap:2px">'+("<small>Text size</small>" if r.random()<.5 or k[0]=="−" else "")+"".join(s.el("button",p,t,'class="b2"',"",f"min-width:32px;padding:0 6px;font-size:{z}px") for t,p,z in a)+"</div>"
    def article(s):
        r=s.r; t=s.head(); s.fn=0; S=r.sample(["History","Origins","Design","Usage","In popular culture","Criticism","Early years","Reception","Geography","Notes","Further reading","Legacy","See also"],r.randint(4,8)); wiki=r.random()<.5
        toc=s.el("div",["the table of contents","the contents box"],"<b>Contents</b>"+"".join(s.el("a",[f"the {x.lower()} link in the contents",f'"{x}" in the contents',f"to jump to {x.lower()}",f"to go to the {x.lower()} section",f"to read about the {x.lower()}" if x not in("See also","Notes","Further reading") else f"to go to {x.lower()}"],f"{i+1} {x}","class=l",x,"display:block;margin:6px 0;width:fit-content") for i,x in enumerate(S)),'class="card"' if r.random()<.5 else "","",f"padding:12px;width:{r.randint(180,240)}px;flex:none")
        tl=[]
        if wiki: tl="".join(s.el("a",s.lab(x,"tab","link")+p,x,"class=l",x) for x,p in (("Article",[]),("Talk",["to discuss the article","to see the discussion"]),("Read",[]),("Edit",["to edit the article","to change the article"]),("View history",["to see earlier versions","to see who changed the article"])))
        else:
            a=s.person(); tl=s.el("a",[f'"{a}"',"the author","the name of the author",f"to see more articles by {a}",f"to see who wrote this",a.lower()],"By "+a,"class=l",a)+s.tx(["the date of the article","when it was published"],f"{r.randint(1,28)} {r.choice(['March','June','October'])} 2026",f"color:{s.mut}")+"".join(s.sign(k) for k in r.sample(["share","print","bookmark","comment","thumb","mail"],r.randint(1,4)))
        if r.random()<.4: tl+=s.fontsize()
        ln="" if r.random()<.6 else '<div class="row" style="gap:12px;font-size:13px">'+"".join(s.el("a",s.lab(x,"link")+[f"to read this in {LN2[x]}",f"to switch to {LN2[x]}",f"to see the {LN2[x]} version"],x,"class=l",x) for x in r.sample(list(LANG),r.randint(2,5)))+"</div>"; s.has|={"globe"} if ln else set()
        b=s.prose(r.randint(1,2))
        for x in S[:r.randint(2,3)]: b+=f'<div class="row" style="gap:10px">{s.tx([f"the {x.lower()} heading",f"the heading {x.lower()}"],x,"width:fit-content","h2")}{s.el("a",[f"the edit link next to {x.lower()}",f"to edit the {x.lower()} section"],"[edit]","class=l","","font-size:12px") if wiki else ""}</div>'+s.prose(1)
        im=f'<div style="width:{r.randint(200,300)}px;flex:none">{s.pict(["the picture in the article","the picture","the photo","to see the photo larger","to enlarge the picture"],f"height:{r.randint(130,210)}px")}{s.tx(["the caption","the text under the picture"],s.words(4,8),f"color:{s.mut};font-size:12px;display:block;margin-top:4px")}</div>' if r.random()<.7 else ""
        nx="" if r.random()<.6 else f'<div class="row" style="justify-content:space-between">{s.el("a",["the previous article link","to read the previous article","to go to the previous article"],"← Previous article","class=l","Previous article")}{s.el("a",["the next article link","to read the next article","to go to the next article"],"Next article →","class=l","Next article")}</div>'
        tg="" if r.random()<.6 else '<div class="row" style="gap:8px">'+"".join(s.el("a",[f"the {x.lower()} tag",f'the "{x}" tag',f"to see more about {x.lower()}",f"to see all articles about {x.lower()}"],f"#{x.lower()}",'class="b2"',x,"min-height:24px;padding:0 8px;font-size:12px") for x in r.sample(TOPIC,3))+"</div>"
        return f'{s.tx(["the title","the page title","the title of the article"],t,"width:fit-content;max-width:90%","h1")}<div class="row" style="gap:16px;margin:6px 0">{tl}</div>{ln}{nx}<div style="display:flex;gap:26px;align-items:flex-start">{toc if r.random()<.75 else ""}<div style="flex:1;max-width:760px">{tg}{b}</div>{im}</div>'
    def steps(s):
        """a booking or order in steps, with choices as tiles"""
        r=s.r; kind=r.choice(["trip","order","visit","quote"]); N={"trip":["Travel","Passengers","Seats","Payment"],"order":["Cart","Address","Delivery","Payment"],"visit":["Service","Date and time","Your details","Confirm"],"quote":["Project","Budget","Contact"]}[kind]; on=r.randrange(len(N))
        bar='<div class="row" style="gap:26px;margin:10px 0 18px">'+"".join(s.el("div",[f"step {i+1}",f"the {x.lower()} step",f"the {s.ORD[i]} step",f"to go to the {x.lower()} step",f'"{x}"']+([f"to go back to {x.lower()}"] if i<on else []),f'<span style="width:26px;height:26px;border-radius:50%;background:{s.c1 if i<=on else s.mut};color:#fff;{big()}">{i+1}</span><span>{x}</span>',"class=row",x,"gap:8px") for i,x in enumerate(N))+"</div>"
        def tiles(q,X,g):
            c=r.randrange(len(X)); return f'<div style="margin:16px 0"><b>{q}</b><div class="row" style="gap:10px;margin-top:8px;flex-wrap:wrap">'+"".join(s.el("div",s.lab(x,"option","button")+[f.format(x.lower()) for f in g]+p,(s.svg(k,18) if k else "")+f"<span>{H(x)}</span>",f'class="{"b" if i==c else "b2"}"',x,"padding:8px 16px;gap:8px") for i,(x,k,p) in enumerate(X))+"</div></div>"
        def count(X):
            o=""
            for x,y in X: l=x.lower(); o+=f'<div class="row" style="justify-content:space-between;width:280px;margin:8px 0"><span>{x}</span><div class="row" style="gap:10px">{s.el("button",[f"the minus next to {l}",f"to remove {y}",f"the minus button for {l}"],"−","class=b2",st="min-width:32px;min-height:32px;padding:0;border-radius:50%")}<b>{r.randint(0,4)}</b>{s.el("button",[f"the plus next to {l}",f"to add {y}",f"the plus button for {l}"],"+","class=b2",st="min-width:32px;min-height:32px;padding:0;border-radius:50%")}</div></div>'
            return o
        def when(l,p): return s.el("div",[f"the {l.lower()} field",f'the "{l}" field',f"the {l.lower()} box"]+p,f'<small>{l}</small><div class="row" style="justify-content:space-between"><span>{r.choice(["Select date","dd/mm/yyyy","Add date",str(r.randint(1,28))+r.choice([" Apr"," Jun"," Sep"])+" 2026"])}</span>{s.svg("calendar",16)}</div>','class="i"',l,"padding:6px 12px;width:200px;height:50px")
        D=[lambda:tiles(r.choice(["Preferred contact method","How can we reach you?","Contact me by"]),r.sample([("Email","mail",["to be contacted by email","to get an answer by email","to choose email as the contact method"]),("Phone","phone",["to be called back","to be contacted by phone","to choose phone as the contact method"]),("Text message","comment",["to get a text message","to be contacted by text"]),("WhatsApp",None,["to be contacted on whatsapp"]),("Post",None,["to get a letter"])],r.randint(2,4)),[]),
           lambda:tiles("Payment method",r.sample([("Credit card","lock",["to pay by card","to pay with a credit card"]),("PayPal",None,["to pay with paypal"]),("iDEAL",None,["to pay with ideal"]),("Bank transfer",None,["to pay by bank transfer"]),("Apple Pay",None,["to pay with apple pay"]),("Gift card",None,["to pay with a gift card"])],r.randint(2,5)),["to choose {}"]),
           lambda:tiles("Delivery",[("Standard",None,["to choose the normal delivery"]),("Express",None,["to get it faster","to choose fast delivery"]),("Pick up in store",None,["to pick it up myself","to collect it from the shop"])],["to choose {} delivery"]),
           lambda:tiles("Trip type",[("Round trip",None,["to book a trip there and back","to book a return flight"]),("One way",None,["to book only the way there","to book a single trip"]),("Multi-city",None,["to visit several cities"])],["to choose {}"]),
           lambda:tiles("Class",[(x,None,[]) for x in ("Economy","Business","First")],["to fly {}","to travel in {} class","to choose {} class"]),
           lambda:f'<div style="margin:14px 0"><b>{r.choice(["Who is coming?","Passengers","Guests"])}</b>{count(r.sample([("Adults","an adult"),("Children","a child"),("Infants","a baby"),("Pets","a pet"),("Rooms","a room")],r.randint(2,4)))}</div>',
           lambda:f'<div class="row" style="gap:12px;margin:14px 0">{when(*r.choice([("Departure",["to select the departure date","to choose when to leave","to specify a departure date","to open the calendar to choose the departure date"]),("Check-in",["to select the check-in date","to choose the arrival date","to specify when I arrive"]),("Start date",["to select a start date","to choose when it starts"])]))}{when(*r.choice([("Return",["to select the return date","to choose when to come back","to specify a return date"]),("Check-out",["to select the check-out date","to choose when to leave the hotel"]),("End date",["to select an end date","to choose when it ends"])]))}</div>',
           lambda:f'<div style="margin:12px 0">{"".join(s.field(k,"top") for k in r.sample(["name","email","phone","city","street","zip","message","company","coupon"],r.randint(2,4)))}</div>',
           lambda:s.el("div",["the upload area","the box to drop files","to upload a file","to add a document","to attach a photo"],s.svg("upload",26)+"<div>Drag a file here or browse</div>","","Drag a file here or browse",f"border:2px dashed {s.mut};border-radius:{s.rad}px;padding:22px;width:360px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:6px;margin:12px 0")]
        B="".join(f() for f in r.sample(D,r.randint(2,4))); s.has|={"calendar","upload"}
        if r.random()<.5: B+=s.check(r.choice(s.CHK))
        nv=f'<div class="row" style="margin:18px 0">{s.btn("Back","b2") if on else ""}{s.btn(r.choice(["Continue","Next","Book now","Confirm","Pay now"]),"b")}</div>'
        tot=s.el("div",["the order summary","the summary"],f'<b>Summary</b><div class="row" style="justify-content:space-between;margin:8px 0"><span>Subtotal</span>{s.tx(["the subtotal"],f"${r.randint(50,400)}.00")}</div><div class="row" style="justify-content:space-between"><span>Total</span>{s.tx(["the total","the total price","how much I have to pay"],f"${r.randint(401,900)}.50","font-weight:700")}</div>{s.el("a",["the promo code link","to enter a discount code","to use a coupon"],"Have a promo code?","class=l","Have a promo code?","display:block;margin-top:8px;width:fit-content")}',"class=card","",f"padding:16px;width:270px;flex:none") if r.random()<.5 else ""
        return f'{s.tx(["the page title"],r.choice(["Book your trip","Checkout","Make an appointment","Get a quote","Complete your order"]),"width:fit-content","h1")}{bar if r.random()<.75 else ""}<div style="display:flex;gap:40px;align-items:flex-start"><div style="flex:1">{B}{nv}</div>{tot}</div>'
    def login(s):
        r=s.r; up=r.random()<.35; w=r.randint(320,420); s.fw=w-60; soc="".join(s.el("button",s.lab(f"{a} {b}","button")+[f"to {v} with {b.lower()}" for v in ("sign up","register") ]+[f"the {b.lower()} button"] if up else s.lab(f"{a} {b}","button")+[f"to {v} with {b.lower()}" for v in ("log in","sign in")]+[f"to use my {b.lower()} account",f"the {b.lower()} button"],(s.I.svg("logos",[b.lower()+"-icon",b.lower()],18) or "")+f"<span>{a} {b}</span>",'class="b2"',f"{a} {b}","width:100%;margin:4px 0;gap:10px") for a in [r.choice(["Continue with","Sign in with","Log in with"]) if not up else r.choice(["Sign up with","Continue with"])] for b in r.sample(["Google","Facebook","Apple","GitHub","Microsoft"],r.randint(0,3)))
        ks=["name","email","password"] if up else [r.choice(["email","user"]),"password"]; f="".join(s.field(k,r.choice(["top","in"])) for k in ks)
        e=s.check(r.choice(["Remember me","Keep me signed in"]) if not up else "I agree to the terms and conditions") if r.random()<.7 else ""; x=r.choice(["Forgot password?","Forgot your password?"]); fp=s.el("a",s.lab(x.rstrip("?"),"link")+GO["Forgot password"]+["the link for a forgotten password"],x,"class=l",x) if not up else ""
        y=("Already have an account?","Log in") if up else r.choice([("New here?","Create account"),("Don't have an account?","Sign up")]); z=f'<div style="margin-top:14px">{y[0]} {s.el("a",s.lab(y[1],"link")+GO[y[1]],y[1],"class=l",y[1])}</div>'
        t=r.choice(["Create your account","Join us","Sign up"]) if up else r.choice(["Welcome back","Sign in to your account","Log in","Hello again"]); b=s.btn(r.choice(["Sign up","Create account","Register"]) if up else r.choice(["Log in","Sign in","Continue"]),"b"); parts=[f"<div>{f}{e}<div style='margin:12px 0'>{b}</div>{fp}</div>",f"<div>{soc}</div>"]; parts=parts if r.random()<.6 else parts[::-1]
        return f'<div class="card" style="width:{w}px;margin:{r.randint(10,60)}px auto;padding:30px"><h2>{t}</h2>{parts[0]}<div style="text-align:center;color:{s.mut};margin:10px">{"or" if soc else ""}</div>{parts[1]}{z}</div>'
    def news(s):
        r=s.r; X=list(dict.fromkeys(s.head() for _ in range(12))); T=r.sample(TOPIC,r.randint(5,9)); bar='<div class="row" style="gap:20px;padding:8px 0;border-bottom:2px solid %s">%s</div>'%(s.c1,"".join(s.el("a",s.lab(x,"link","section","category")+[f"to read {x.lower()} news",f"to see the {x.lower()} news",f"to go to the {x.lower()} section"],x,"",x,"font-weight:600") for x in T))
        def story(h,n,z,w,ph):
            k=" ".join(h.lower().split()[-3:]) if s.l2 is None else h; c=r.choice(TOPIC); return f'<div style="width:{w}px">{s.pict([f"the picture of the {n} story",f"the photo above the story about {k}",f"the picture of the article about {k}"],f"height:{ph}px") if ph else ""}{s.tx([f"the category of the {n} story"],c,f"color:{s.c1};font-size:12px;display:block;width:fit-content;margin-top:6px")}{s.el("a",[chr(34)+h+chr(34),h.lower(),f"the {n} story",f"the {n} headline",f"to read the {n} story",f"to read about {k}",f"to read the article about {k}",f"the headline about {k}"],H(h),"class=t",h,f"font-size:{z}px;display:block")}{s.tx([f"when the {n} story was posted",f"the time of the {n} story"],f"{r.randint(2,59)} minutes ago",f"color:{s.mut};font-size:12px") if r.random()<.5 else ""}</div>'
        k=r.randint(2,4); w=r.randint(180,260); body=story(X[0],"main",26,r.randint(420,560),r.randint(200,300))+f'<div style="display:grid;grid-template-columns:repeat(2,{w}px);gap:18px">{"".join(story(h,s.ORD[i+1],16,w,r.choice([0,110,130])) for i,h in enumerate(X[1:1+k]))}</div>'
        ml=X[1+k:1+k+r.randint(3,5)]; side="" if r.random()<.4 else f'<div style="width:230px;flex:none">{s.head2("Most read")}{"".join(s.el("a",[f"the {s.ORD[i]} most read story",f"number {i+1} in the most read list",chr(34)+h+chr(34),h.lower(),f"to read the {s.ORD[i]} most read article"],f"<b style=color:{s.c1}>{i+1}</b><span>{H(h)}</span>","class=row",h,"margin:10px 0;align-items:flex-start") for i,h in enumerate(ml))}</div>'
        nl="" if r.random()<.6 else f'<div class="card row" style="padding:14px;margin-top:16px"><b>{r.choice(["Get our newsletter","The morning briefing"])}</b>{s.el("input",["the email field","the field for the newsletter","to enter my email address for the newsletter","to type my email"],"","class=i placeholder=Email","Email",f"width:220px;height:{s.h}px")}{s.btn("Subscribe","b")}</div>'
        return bar+f'<div style="display:flex;gap:24px;margin-top:14px;align-items:flex-start">{body}{side}</div>{nl}'+(f'<div style="margin:14px 0">{s.btn("Load more","b2")}</div>' if r.random()<.4 else "")
    def maps(s):
        r=s.r; P=r.sample(["Café Linden","Museum of Glass","Harbor Hotel","City Library","Green Park","Old Mill Bakery","Riverside Cinema","Central Station","Corner Pharmacy","Bike Repair West"],r.randint(4,7)); dk=s.dark; a,b,c=("#2a3038","#4a525e","#1d3a55") if dk else (r.choice(["#e8eef0","#f2efe9"]),"#fff","#a8d3f0"); s.has|={"pin","zoomin","zoomout"}
        ln="".join(f'<div style="position:absolute;background:{b};left:{r.randint(-10,90)}%;top:{r.randint(-10,90)}%;width:{r.randint(40,130)}%;height:{r.choice([6,8,14])}px;transform:rotate({r.choice([0,90,r.randint(-60,60)])}deg)"></div>' for _ in range(14))+f'<div style="position:absolute;background:{c};left:{r.randint(0,60)}%;top:{r.randint(0,70)}%;width:{r.randint(20,50)}%;height:{r.randint(10,30)}%;border-radius:40% 60% 50%"></div>'
        pins="".join(s.el("div",[f"the pin of {p.lower()}",f"the {p.lower()} pin on the map",f"{p} on the map",f"the marker for {p.lower()}"],s.svg("pin",30,"color:#d33"),"","",f"position:absolute;left:{r.randint(5,88)}%;top:{r.randint(8,84)}%") for p in P)
        li="".join(s.el("div",[f'"{p}"',p.lower(),f"the {s.ORD[i]} place",f"the {s.ORD[i]} result",f"to see more about {p.lower()}",f"the {p.lower()} result"],f"<b>{p}</b><div><span style='color:#f5a623'>★★★★</span> <small>{r.randint(1,9)}.{r.randint(0,9)} km · {r.choice(['Open','Closes soon','Closed'])}</small></div>","",p,f"padding:10px;border-bottom:1px solid {s.line}") for i,p in enumerate(P))
        B=s.el("button",["the directions button","to get directions","to plan a route","to find the way there","the directions icon"],s.svg("send",18)+"<span>Directions</span>",'class="b"',"Directions","margin:8px;gap:6px")
        zo=f'<div style="position:absolute;right:14px;bottom:{r.randint(14,80)}px;display:flex;flex-direction:column;gap:2px">'+"".join(s.el("button",p,t,'class="card"',"","width:36px;height:36px;font-size:20px;padding:0;color:inherit;"+big()) for t,p in ((s.svg("pin",16),["the my location button","to see where I am","to go to my location","to center the map on me"]),("+",["the zoom in button","to zoom in on the map","to see the map in more detail","to zoom in","the plus on the map"]),("−",["the zoom out button","to zoom out on the map","to see a larger area","to zoom out","the minus on the map"])))+"</div>"
        ly=s.el("button",["the layers button","the satellite button","to see the map from above","to switch to the satellite view","to change the map type"],r.choice(["Satellite","Layers"]),'class="card"',"","position:absolute;left:14px;bottom:14px;padding:10px 14px;color:inherit") if r.random()<.7 else ""
        return f'<div style="display:flex;height:100%;margin:0 -16px"><div style="width:{r.randint(240,320)}px;flex:none;overflow:hidden;background:{s.card}"><div style="padding:10px">{s.search()}</div>{B}{li}</div><div style="flex:1;position:relative;overflow:hidden;background:{a};min-height:600px">{ln}{pins}{zo}{ly}</div></div>'
    def video(s):
        r=s.r; t=s.head(); c=r.choice(CHAN); w=r.randint(560,780); s.has|={"play","pause","volume","settings","full","thumb","share","bookmark","dots"}; ic=lambda k,p,tt="": s.el("button",p,s.svg(k,20),'class="ib"',tt,"color:#fff;border:0")
        ctl=f'<div class="row" style="position:absolute;left:0;right:0;bottom:0;background:#000a;color:#fff;padding:4px 10px;gap:8px">{ic(*r.choice([("pause",["the pause button","to pause the video","to stop the video"]),("play",["the play button","to play the video","to start the video"])]))}{ic("next",["the next video button","to play the next video","to skip to the next video"])}{ic("volume",["the volume button","the mute button","to mute the video","to turn off the sound"])}{s.el("div",["the progress bar","to skip ahead in the video","to jump to another part of the video"],f"<div style=width:{r.randint(10,80)}%;height:100%;background:#f33></div>","","","flex:1;height:8px;background:#fff5")}{s.tx(["the time of the video","how long the video is"],f"{r.randint(0,9)}:{r.randint(10,59)} / {r.randint(10,20)}:{r.randint(10,59)}","font-size:12px")}{s.el("button",["the subtitles button","the captions button","to turn on the subtitles","to see the captions"],"CC","class=ib","CC","color:#fff;border:1px solid #fff;font-size:11px;line-height:12px")}{ic("settings",["the settings button of the video","to change the video quality","to change the playback speed"])}{ic("full",["the full screen button","to watch in full screen","to make the video full screen"])}</div>'
        vid=f'<div style="position:relative;width:{w}px">{s.pict(["the video","the video player","the video picture"],f"width:{w}px;height:{round(w*.56)}px;background:#000")}{ctl}</div>'
        act="".join(s.el("button",p+[f'"{x}"',f"the {x.lower()} button"],s.svg(k,18)+f"<span>{x}</span>",'class="b2"',x,"gap:6px;border-radius:20px") for k,x,p in r.sample([("thumb",f"{r.randint(2,90)}K",["the like button","to like the video"]),("share","Share",["to share the video","to send the video to a friend"]),("bookmark","Save",["to save the video for later","to add the video to a list"]),("download","Download",["to download the video"]),("flag","Report",["to report the video"])],r.randint(2,4)))
        ch=f'<div class="row" style="margin:10px 0;justify-content:space-between;width:{w}px"><div class="row">{s.pict(["the channel picture",f"the round picture of {c.lower()}","the logo of the channel"],"width:40px;height:40px;border-radius:50%;overflow:hidden;flex:none")}<div>{s.el("a",[c.lower(),chr(34)+c+chr(34),"the channel name",f"the {c.lower()} channel",f"to go to the channel {c.lower()}",f"to see more videos by {c.lower()}","to see who made the video"],f"<b>{c}</b>","",c,"display:block;width:fit-content")}{s.tx(["the number of subscribers"],f"{r.randint(2,900)}K subscribers",f"color:{s.mut};font-size:12px")}</div>{s.btn("Subscribe","b",extra=["to follow this channel"])}</div><div class="row" style="gap:8px">{act}</div></div>'
        o=""
        for i,h in enumerate(list(dict.fromkeys(s.head() for _ in range(6)))):
            k=" ".join(h.lower().split()[-3:]) if s.l2 is None else h; d=r.choice(CHAN); o+=f'<div class="row" style="gap:10px;margin-bottom:10px;align-items:flex-start">{s.pict([f"the thumbnail of the {s.ORD[i]} suggested video",f"the picture of the {s.ORD[i]} suggested video",f"to watch the video about {k}"],"width:150px;height:84px;flex:none")}<div>{s.el("a",[chr(34)+h+chr(34),h.lower(),f"the {s.ORD[i]} suggested video",f"to watch the {s.ORD[i]} suggested video",f"the video about {k}"],H(h),"class=t",h,"display:block;font-size:14px")}{s.el("a",[f"the channel of the {s.ORD[i]} suggested video",f"the channel under {h}"],d,"",d,f"color:{s.mut};font-size:12px")}</div></div>'
        cm=f'<div class="row" style="margin-top:12px">{s.el("input",["the comment field","to write a comment","to leave a comment","to say something about the video"],"","class=i placeholder=Add_a_comment...".replace("_","&nbsp;"),"",f"width:{w-80}px;height:36px")}</div>' if r.random()<.6 else ""
        return f'<div style="display:flex;gap:24px;align-items:flex-start"><div>{vid}{s.tx(["the title of the video","the video title"],t,"width:fit-content","h2")}{ch}{cm}</div><div style="flex:1;min-width:0">{o}</div></div>'
    def tiles(s):
        """big pictures with a word on them"""
        r=s.r; C=r.sample(CAT+CITY,r.choice([3,4,6,8])); w=r.randint(180,300); h=r.randint(110,220); over=r.random()<.6; f=lambda x:(f"to visit {x}",f"to see trips to {x}") if x in CITY else (f"to shop for {x.lower()}",f"to see the {x.lower()}")
        return s.head2(r.choice(["Shop by category","Popular destinations","Explore","Collections","Discover"]) )+f'<div style="display:flex;flex-wrap:wrap;gap:{r.randint(10,22)}px;margin:10px 0">'+"".join(s.el("a",[f"the {x.lower()} tile",f"the {x.lower()} picture",f'"{x}"',x.lower(),f"the picture with {x.lower()} on it",*f(x)],s.pic(f"width:{w}px;height:{h}px")+(f'<b style="position:absolute;left:14px;bottom:12px;color:#fff;font-size:20px;text-shadow:0 1px 6px #000">{x}</b>' if over else f'<div style="padding:6px 0">{x}</div>'),"",x,f"position:relative;width:{w}px;border-radius:{min(s.rad,16)}px;overflow:hidden") for x in C)+"</div>"
    def slides(s):
        """a row of pictures with arrows and dots"""
        r=s.r; n=r.randint(3,6); a="".join(s.el("button",p,x,'class="ib"',"",f"position:absolute;{e}:14px;top:44%;background:#0007;color:#fff;border-radius:50%;width:40px;height:40px;font-size:22px;line-height:22px;border:0") for x,e,p in (("‹","left",["the left arrow","the previous slide button","to see the previous slide","to go back one slide"]),("›","right",["the right arrow","the next slide button","to see the next slide","to go to the next slide"])))
        d="".join(s.el("button",[f"the {s.ORD[i]} dot",f"to go to slide {i+1}",f"to see the {s.ORD[i]} slide"],"","","",f"width:12px;height:12px;padding:0;border-radius:50%;border:1px solid #fff;background:{'#fff' if i==0 else '#0005'}") for i in range(n)); t=s.head(); c=r.choice(["Shop","Learn more","Read more","Explore","Book now"])
        return f'<div style="position:relative;height:{r.randint(220,360)}px;overflow:hidden;margin:0 0 14px">{s.pict(["the banner","the big banner","the banner picture"],"position:absolute;inset:0")}<div style="position:absolute;left:60px;bottom:50px;color:#fff;text-shadow:0 1px 6px #000">{s.tx(["the text on the banner","the title on the banner"],t,"width:fit-content;max-width:520px","h1")}{s.btn(c,"b",extra=["the button on the banner"])}</div>{a}<div class="row" style="position:absolute;left:0;right:0;bottom:14px;justify-content:center;gap:8px">{d}</div></div>'
    def row(s,p,inner,t="",st=""): return s.el("div",p,inner,"class=row",t,f"justify-content:space-between;padding:{s.gap+5}px 12px;border-bottom:1px solid {s.line};gap:14px;{st}")
    def repo(s):
        """a place where code is kept"""
        r=s.r; o=s.r.choice(["northwind","acme","lumen","orbit-labs","fernhill"]); n=r.choice(["web-client","parser","tiny-db","docs","image-tools","server","notes-app"]); s.has|={"star","bell"}; k=lambda: f' <span class="bdg" style="position:static;background:{s.mut}">{r.randint(1,900)}</span>'
        T=[("Code",["to see the code","to browse the files"]),("Issues",["to see the reported problems","to see the open issues","to report a problem"]),("Pull requests",["to see the proposed changes","to review changes"]),("Actions",["to see the automatic runs"]),("Wiki",["to read the wiki"]),("Insights",["to see the statistics of the project"]),("Settings",GO["Settings"]),("Releases",["to see the released versions","to download a release"])]
        tabs='<div class="row" style="gap:4px;border-bottom:1px solid %s">%s</div>'%(s.line,"".join(s.el("a",s.lab(x,"tab")+p,x+(k() if r.random()<.4 else ""),"",x,f"padding:8px 12px;{f'border-bottom:2px solid {s.c1}' if i==0 else ''}") for i,(x,p) in enumerate(T[:r.randint(5,8)])))
        act="".join(s.el("button",p+[f'"{x}"',f"the {x.lower()} button"],(s.svg(i,15) if i else "")+f"<span>{x}</span>"+k(),'class="b2"',x,"min-height:28px;padding:0 10px;font-size:13px;gap:6px") for x,i,p in r.sample([("Star","star",["to star the project","to mark the project as a favorite","to show that I like the project"]),("Fork",None,["to fork the project","to make my own copy of the project"]),("Watch","eye",["to follow the project","to get messages about the project"])],r.randint(2,3)))
        F=r.sample(["src","docs","tests","assets","scripts",".github","examples"],r.randint(2,5)); G=r.sample(["README.md","LICENSE","package.json","Cargo.toml","setup.py","index.html","main.rs",".gitignore","Makefile"],r.randint(3,6)); M=["Fix typo","Update version","Add tests","Clean up","First version","Improve speed","Handle empty input"]
        rows="".join(s.row([],s.el("a",([f"the {x} folder",f"to open the {x} folder",f"to see what is in {x}"] if i<len(F) else [f"the {x} file",f"to open {x}",f"to read {x}"])+[f'"{x}"',x],s.svg("folder" if i<len(F) else "file",16)+f"<span>{x}</span>","class=row",x,"gap:8px;width:200px")+s.el("a",[f"the message next to {x}",f"the last change of {x}",f"to see the last change of {x}"],r.choice(M),"","",f"color:{s.mut};flex:1")+s.tx([f"when {x} was changed"],r.choice(["yesterday","2 days ago","last week","3 months ago","last year"]),f"color:{s.mut}")) for i,x in enumerate(F+G))
        br=s.drop(["the branch menu","the branch dropdown","to switch to another branch","to choose a branch"],r.choice(["main","master","develop"])); cl=s.el("button",["the clone button","to copy the project to my computer","to get the address of the project","to download the code"],"Code ▾",'class="b"',""); nw=s.btn(r.choice(["New file","Add file"]),"b2",extra=["to add a file","to create a file"]); cm=s.el("a",["the commits link","to see all changes","to see the history of the project","the number of commits"],f"{r.randint(12,900)} commits","class=l","commits")
        ab=f'<div style="width:240px;flex:none"><h3>About</h3><p>{s.words(6,14)}</p>{s.el("a",["the website of the project","to go to the website of the project"],f"{o}.dev","class=l",f"{o}.dev","display:block;width:fit-content")}{s.el("a",["the license link","to read the license"],"MIT license","class=l","MIT license","display:block;width:fit-content;margin:8px 0")}{s.head2("Contributors",["to see who worked on it"])}<div class="row" style="gap:6px;flex-wrap:wrap">{"".join(s.pict([f"the {s.ORD[i]} contributor",f"the picture of the {s.ORD[i]} contributor"],"width:32px;height:32px;border-radius:50%;overflow:hidden") for i in range(r.randint(2,6)))}</div></div>' if r.random()<.7 else ""
        return f'<div class="row" style="justify-content:space-between;margin:10px 0"><div style="font-size:20px">{s.el("a",[o,f"the owner of the project",f"to see all projects of {o}",f"to go to {o}"],o,"class=l",o)} / {s.el("a",[n,"the name of the project",f"the {n} project"],f"<b>{n}</b>","class=l",n)}</div><div class="row" style="gap:8px">{act}</div></div>{tabs}<div style="display:flex;gap:28px;margin-top:14px;align-items:flex-start"><div style="flex:1"><div class="row" style="justify-content:space-between;margin-bottom:10px"><div class="row">{br}{cm}</div><div class="row">{nw}{cl}</div></div><div class="card">{rows}</div></div>{ab}</div>'
    def thread(s):
        """a post with answers"""
        r=s.r; a=s.person().split()[0]; t=s.head(); s.has|={"comment","share","bookmark","dots"}; u=lambda n:[f"the upvote button of {n}",f"the up arrow next to {n}",f"to upvote {n}",f"to give {n} a point"]; d=lambda n:[f"the downvote button of {n}",f"the down arrow next to {n}",f"to downvote {n}"]
        def vote(n): return f'<div class="row" style="gap:4px">{s.el("button",u(n),"▲","class=ib","","padding:4px;font-size:13px;line-height:14px")}{s.tx([f"the score of {n}",f"how many points {n} has"],str(r.randint(1,4000)),"font-weight:600")}{s.el("button",d(n),"▼","class=ib","","padding:4px;font-size:13px;line-height:14px")}</div>'
        def act(n,X): return "".join(s.el("button",[f"the {x.lower()} button of {n}",f"the {x.lower()} link under {n}"]+[q.format(n) for q in p],x,"class=l",x,f"color:{s.mut};font-size:13px") for x,p in X)
        X=[("Reply",["to reply to {}","to answer {}"]),("Share",["to share {}"]),("Report",["to report {}"]),("Save",["to save {} for later"])]; o=""; N=list(dict.fromkeys(s.person().split()[0]+r.choice(["","_77","42","TheGreat","_dev"]) for _ in range(r.randint(3,6))))
        for i,x in enumerate(N):
            n=f"{x}'s comment" if r.random()<.6 else f"the {s.ORD[i]} comment"; o+=f'<div style="margin:12px 0 12px {r.choice([0,0,28,56])}px;border-left:2px solid {s.line};padding-left:12px"><div class="row" style="gap:8px">{s.pict([f"the picture of {x}",f"the round picture next to {x}"],"width:26px;height:26px;border-radius:50%;overflow:hidden;flex:none")}{s.el("a",[x,f"the name {x}",f"to see the profile of {x}",f"who wrote the {s.ORD[i]} comment"],f"<b>{x}</b>","",x)}{s.tx([f"when {x} wrote this"],f"{r.randint(1,23)}h ago",f"color:{s.mut};font-size:12px")}{s.el("button",[f"to collapse {n}",f"to hide the answers to {x}",f"the minus next to {x}"],"[–]","class=l","","font-size:12px") if r.random()<.4 else ""}</div>{s.el("p",[f"the text of {n}",f"what {x} wrote",f"to read {n}"],s.words(8,30),"","","margin:6px 0;max-width:640px")}<div class="row" style="gap:12px">{vote(n)}{act(n,X[:r.randint(1,4)])}</div></div>'
        bx=f'<div style="margin:14px 0">{s.el("textarea",["the comment field","the box to write a comment","to write a comment","to join the discussion","to say what I think"],"","class=i placeholder=Comment","Comment",f"width:{r.randint(420,680)}px;height:{r.randint(54,100)}px;display:block;margin-bottom:8px")}{s.el("button",["the button to post the comment","to post my comment","to publish my comment",chr(34)+"Post"+chr(34)],"Post","class=b","Post")}</div>'
        so=s.drop(["the sort comments menu","to sort the comments","to see the newest comments first"],r.choice(["Best","Top","Newest first"]))
        return f'<div style="max-width:820px"><div class="row" style="gap:8px;font-size:13px">{s.el("a",[f"the name {a}",f"who posted this",f"to see the profile of {a}"],a,"class=l",a)}{s.tx(["when this was posted"],"5 hours ago",f"color:{s.mut}")}</div>{s.tx(["the title of the post","the title"],t,"width:fit-content","h1")}<p>{s.words(20,50)}</p>{s.pict(["the picture in the post","to see the picture larger"],f"width:{r.randint(300,520)}px;height:{r.randint(140,240)}px") if r.random()<.5 else ""}<div class="row" style="gap:14px;margin:10px 0">{vote("the post")}{"".join(s.sign(k) for k in r.sample(["comment","share","bookmark","dots"],3))}</div>{bx}<div class="row" style="justify-content:space-between">{s.tx(["the number of comments"],f"{r.randint(3,400)} comments","font-weight:600")}{so}</div>{o}</div>'
    def basket(s):
        """a cart or a list of orders, where a row can be meant as a whole"""
        r=s.r; ord_=r.random()<.45; n=r.randint(2,5); o=""; N=r.sample(s.THING,n)
        for i,t in enumerate(N):
            l=t.lower(); w=s.ORD[i]; k="order" if ord_ else "product"; no=f"#{r.randint(10000,99999)}"
            im=s.pict([f"the picture of the {l}",f"the picture of the {w} {k}"],f"width:{r.randint(70,110)}px;height:80px;flex:none")
            if ord_: body=f'<div style="flex:1">{s.el("a",[f"order {no}",no,f"the number of the {w} order"],"Order "+no,"class=l",no)}<div>{s.el("a",[l,chr(34)+t+chr(34)],t,"",t)}</div>{s.tx([f"the date of the {w} order"],f"{r.randint(1,28)} {r.choice(['May','July'])} 2026",f"color:{s.mut}")}</div>{s.tx([f"the status of the {w} order",f"to see where the {l} is"],r.choice(["Delivered","On its way","Processing","Cancelled"]))}{s.el("button",[f"to order the {l} again",f"the buy again button for {l}"],"Buy again","class=b2","Buy again") if r.random()<.5 else ""}{s.el("button",[f"to track the {w} order",f"the track button for {l}",f"to follow the package with the {l}"],"Track","class=b2","Track") if r.random()<.5 else ""}'
            else: body=f'<div style="flex:1">{s.el("a",[l,chr(34)+t+chr(34),f"the {l} link"],t,"class=t",t)}<div style="color:{s.mut}">{r.choice(["Size M","Blue","In stock","Ships tomorrow"])}</div></div><div class="row" style="gap:0">{s.el("button",[f"the minus next to {l}",f"to order one {l} less"],"−","class=b2",st="min-width:30px;min-height:30px;padding:0")}{s.el("input",[f"the quantity of {l}",f"to change how many {l} I want"],"",f"class=i value={r.randint(1,4)}","","width:42px;height:30px;text-align:center")}{s.el("button",[f"the plus next to {l}",f"to order one more {l}"],"+","class=b2",st="min-width:30px;min-height:30px;padding:0")}</div>{s.tx([f"the price of the {l}"],f"${r.randint(5,300)}.{r.choice(['99','00'])}","font-weight:700")}{s.sign("trash",t,18) if r.random()<.6 else s.btn("Remove","l",t)}'
            o+=s.row([f"the {w} {k}",f"the row of the {l}",f"the {w} {k} in the {'list' if ord_ else 'cart'}",f"to see the details of the {w} {k}",f"to see more about the {w} {k}"]+(["the last "+k] if i==n-1 else []),im+body)
        h=s.tx(["the page title"],"Your orders" if ord_ else r.choice(["Shopping cart","Your basket","Your cart"]),"width:fit-content","h1")
        if ord_: return h+f'<div class="row" style="margin:10px 0">{"".join(s.el("a",s.lab(x,"tab")+p,x,"",x,"padding:8px 12px") for x,p in (("All",["to see all orders"]),("Open",["to see the orders that are not here yet"]),("Returns",["to send something back","to return something"])))}{s.drop(["the period menu","to see older orders","to choose another year"],"Last 3 months")}</div><div class="card">{o}</div>'
        return h+f'<div style="display:flex;gap:28px;align-items:flex-start"><div class="card" style="flex:1">{o}</div><div class="card" style="width:290px;padding:18px;flex:none"><b>Order summary</b><div class="row" style="justify-content:space-between;margin:10px 0"><span>Shipping</span>{s.tx(["the shipping costs","what the shipping costs"],"$4.95")}</div><div class="row" style="justify-content:space-between"><span>Total</span>{s.tx(["the total","the total price","how much I have to pay"],f"${r.randint(50,900)}.45","font-weight:700")}</div><div class="row" style="gap:6px;margin:12px 0">{s.el("input",FG["coupon"]+["the promo code field","the discount code field"],"","class=i placeholder=Promo_code".replace("_","&nbsp;"),"","width:150px;height:34px")}{s.el("button",["the apply button","to apply the discount code","to use the code"],"Apply","class=b2","Apply")}</div>{s.btn("Checkout","b")}<div style="margin-top:10px">{s.el("a",["the continue shopping link","to keep shopping","to go back to the shop"],"Continue shopping","class=l","Continue shopping")}</div></div></div>'
    def prefs(s):
        """settings with a choice on every line"""
        r=s.r; C=[("Units","units",["Metric","Imperial"],"to use {} units"),("Distance","distance",["Kilometers","Miles"],"to show distances in {}"),("Clock","clock",["24-hour","12-hour"],"to use the {} clock"),("First day of the week","first day of the week",["Monday","Sunday","Saturday"],"to start the week on {}"),("Theme","theme",["Light","Dark","System"],"to use the {} theme"),("Text size","text size",["Small","Medium","Large"],"to make the text {}"),("Date format","date format",["DD/MM/YYYY","MM/DD/YYYY"],"to write dates as {}"),("Layout","layout",["Comfortable","Compact"],"to use the {} layout"),("Who can see my profile","profile visibility",["Everyone","Friends","Nobody"],"to let {} see my profile"),("Start page","start page",["Home","Inbox","Last opened"],"to start with {}"),("Video quality","video quality",["Auto","High","Low"],"to set the video quality to {}"),("Reading speed","reading speed",["0.75x","1x","1.5x"],"to read at {}")]; o=""
        for h,l,X,f in r.sample(C,r.randint(5,9)):
            m=r.choice(["seg","radio","drop","drop"]); c=r.randrange(len(X)); base=[f"to change the {l}",f"to set the {l}",f"to adjust the {l}",f"the {l} setting"]; sub=f"<br><small>{s.words(4,9)}</small>" if r.random()<.4 else ""
            if m=="drop": o+=s.row([],f"<div>{h}{sub}</div>"+s.drop(base+[f"the {l} menu",f"the {l} dropdown"],X[c])); continue
            if m=="seg": k='<div class="row" style="gap:0">'+"".join(s.el("button",s.lab(x,"option","button")+[f.format(x.lower()),f.format(x)],x,f'class="{"b" if i==c else "b2"}"',x,"border-radius:0;min-height:30px") for i,x in enumerate(X))+"</div>"; o+=s.row(base,f"<div>{h}{sub}</div>{k}"); continue
            o+=s.row(base,f"<div>{h}{sub}</div>")+"".join(s.el("div",s.lab(x,"option","radio button")+[f.format(x.lower()),f"the row with {x}"],f'<span style="width:{s.cb}px;height:{s.cb}px;border-radius:50%;border:{f"5px solid {s.c1}" if i==c else f"1px solid {s.mut}"};flex:none"></span><span>{x}</span>',"class=row",x,f"padding:{s.gap+3}px 12px {s.gap+3}px 30px;gap:10px") for i,x in enumerate(X))
        T="".join(s.toggle(x) for x in r.sample(["Show post previews","Play videos automatically","Open links in a new tab","Send usage data","Show read messages","Use less data","Play a sound","Ask before closing"],r.randint(0,3)))
        S=r.sample(["Account","Privacy","Notifications","Appearance","Language","Billing","Security","Connected apps","Accessibility","Data and storage"],r.randint(5,8)); side=f'<div style="width:210px;flex:none">{"".join(s.el("a",s.lab(x,"page","tab","menu item")+go(x),x,"",x,f"display:block;padding:{s.gap+3}px 12px;border-radius:{s.rad}px;{f'background:{s.soft};font-weight:600' if i==2 else ''}") for i,x in enumerate(S))}</div>'
        return f'{s.tx(["the page title"],r.choice(["Settings","Preferences"]),"width:fit-content","h1")}<div style="display:flex;gap:30px;align-items:flex-start">{side}<div style="flex:1;max-width:{r.randint(560,860)}px"><div class="card">{o}</div>{T}<div class="row" style="margin-top:14px">{s.btn("Save changes","b")}{s.btn("Reset","b2",extra=["to go back to the default settings"])}</div></div></div>'
    def writer(s):
        """a text editor with a full toolbar"""
        r=s.r; s.has|=set("undo redo bold italic underline left center bullets link image print comment zoomin".split()); B=lambda k,p=(): s.sign(k,size=18,extra=list(p)); V=lambda t,p,st="": s.el("button",p,t,'class="ib"',"",f"font-size:17px;line-height:20px;min-width:28px;{st}"); sep=f'<span style="width:1px;height:22px;background:{s.line}"></span>'
        sz=r.choice([10,11,12,14]); G=[B("undo")+B("redo")+B("print"),s.drop(["the zoom menu","to change the zoom","to see the page larger or smaller"],r.choice(["100%","125%","90%"]),"min-height:28px"),s.drop(["the style menu","to make this a heading","to change the paragraph style"],r.choice(["Normal text","Heading 1","Title"]),"min-height:28px"),s.drop(["the font menu","to change the font","to choose another font"],r.choice(["Arial","Georgia","Calibri"]),"min-height:28px"),
           '<div class="row" style="gap:2px">'+V("−",["to decrease the font size","to make the letters smaller","the minus next to the font size"])+s.el("input",["the font size field","the font size box","to type a font size"],"",f"class=i value={sz}","","width:40px;height:28px;text-align:center;padding:0")+V("+",["to increase the font size","to make the letters larger","the plus next to the font size"])+"</div>",
           B("bold")+B("italic")+B("underline")+V("<s>S</s>",["the strikethrough button","to cross out the text","to strike through the text"])+V(f'<span style="border-bottom:3px solid #d22">A</span>',["the text color button","to change the color of the text","the a with the red line"])+V(f'<span style="background:#fe6">✎</span>',["the highlight button","to mark the text with a color","to highlight the text"]),B("link")+B("image")+B("comment"),
           B("left")+B("center")+V("↕",["the line spacing button","to change the space between the lines"])+B("bullets")+V("1.",["the numbered list button","to make a numbered list"])+V("⇤",["the decrease indent button","to move the text to the left","to make the indent smaller"])+V("⇥",["the increase indent button","to move the text to the right","to make the indent larger"])+V("x²",["the superscript button","to put the text a little higher"])+V("⌫",["the clear formatting button","to remove the formatting"])]
        bar=sep.join(G[:r.randint(5,8)]); M="".join(s.el("div",s.lab(x,"menu")+p,x,"",x,"padding:4px 10px") for x,p in (("File",["to open or print a file"]),("Edit",[]),("View",[]),("Insert",["to insert something"]),("Format",[]),("Tools",["to count the words","to check the spelling"]),("Help",[])))
        t=s.head(); d=r.choice(s.DOC); return f'<div style="display:flex;flex-direction:column;height:100%"><div class="row" style="justify-content:space-between;padding:6px 12px"><div>{s.el("input",["the document title","the name of the document","to rename the document","to change the title of the document"],"",f"class=i value={chr(34)}{H(d)}{chr(34)}",d,"width:260px;height:30px")}<div class="row" style="gap:0;font-size:14px">{M}</div></div><div class="row">{s.sign("clock",extra=["to see earlier versions"])}{s.btn("Share","b",extra=["to let others see the document","to work on it with others"])}</div></div><div class="row" style="background:{s.soft};padding:4px 12px;gap:8px;flex-wrap:wrap;border-radius:{min(s.rad,20)}px">{bar}</div><div style="flex:1;background:{s.soft};overflow:hidden;margin-top:6px;display:flex;justify-content:center">{s.el("div",["the page","the text area","to type in the document","to start writing","the body of the document"],f"<h1>{H(t)}</h1><p>{s.words(30,60)}</p><p>{s.words(20,50)}</p>","","",f"background:{'#222' if s.dark else '#fff'};width:{r.randint(560,760)}px;margin-top:20px;padding:50px 60px;min-height:500px")}</div></div>'
    def site(s):
        """one of the pages above between a header and a footer"""
        r=s.r; s.fn=0; s.ar=r.choice([.75,1,1,1.25]); f=r.choices([s.shop,s.product,s.article,s.steps,s.login,s.news,s.maps,s.video,s.tiles,s.repo,s.thread,s.basket,s.prefs,s.writer],s.mix or [5,4,4,4,2,3,1.5,2,2,3,3,3.5,3.5,3.5])[0]
        if f==s.writer: return s.writer()
        top=s.strip() if r.random()<.6 else ""; hd=s.header(); sl=s.slides() if f==s.tiles and r.random()<.7 or r.random()<.06 else ""; b=f()
        if f==s.tiles and r.random()<.6: b+=f'<div class="row" style="gap:16px;align-items:flex-start">{"".join(s.goods(4,r.randint(150,210)))}</div>'
        return f'<div style="display:flex;flex-direction:column;min-height:100%">{top}{hd}{sl}<div style="flex:1;padding:10px {r.choice([16,40,70,110]) if f!=s.maps else 16}px">{b}</div></div>'+(s.footer() if r.random()<.25 and f!=s.maps else "")+(s.popup() if r.random()<.08 else s.cookies() if r.random()<.12 else "")
    def missing(s):
        """goals that nothing on this screen can do"""
        a=" ".join(q for e in s.e for q in e["p"]+[e["t"]]).lower(); o=[s.r.choice(p) for k,p in NEG if not any(x in a for x in k)]; s.r.shuffle(o); s.no=o[:5]+s.no
