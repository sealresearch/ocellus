"""made-up web pages, apps and desktops where every part is known, with the words people use for them -> name000.bin + name000.json like fetch.py.
pages.py out n shard [seed]      needs playwright with Chromium, icon sets (iconify json) in ICONS and pictures in IMG"""
import os,sys,re,json,random,html,glob,collections,tempfile,colorsys
from goals import Web,SG,TOP,SN,BN,GO,CH,FG,go
DESK=int(os.environ.get("DESK","0"))  # 1: desktops like the real ones, see shell.py
FRAME=int(os.environ.get("FRAME","0"))  # 1: mostly browsers on a desktop
CAL=int(os.environ.get("CAL","0"))  # 1: calendars and date pickers, see cal.py
GOAL=int(os.environ.get("GOAL","0"))  # 1: shops, articles, bookings and more, asked for by what somebody wants to do, see goals.py
ICONS=os.environ.get("ICONS","/w/pg"); IMG=os.environ.get("IMG","/w/pg/img"); H=html.escape
SIZES=[(1376,768),(1280,800),(1504,992),(1024,768),(1280,736),(1440,896),(1600,896),(1920,1088),(1728,1120),(1664,1056)]
# sign: names in the icon sets | what people call it
SIGN={k:[x.split(",") for x in v.split("|")] for k,v in {
"search":"search,magnify,magnifying-glass|the magnifying glass,the search icon,the search button,the magnifier",
"menu":"menu,menu-2,hamburger,list,navigation|the menu button,the hamburger menu,the menu icon,the three lines,the main menu",
"cart":"shopping-cart,cart,cart-outline,shopping-bag|the cart,the shopping cart,the cart icon,my cart,the basket,the shopping cart icon",
"user":"user,account-circle,person-circle,user-circle,person,account|the profile icon,my account,the account icon,the user icon,my profile,the account button",
"bell":"bell,notifications,alert,notification|the bell,the notifications,the notification icon,the bell icon,the notifications button",
"settings":"settings,gear,cog,cog-outline|the settings,the gear icon,the settings icon,the settings button,the cog",
"heart":"heart,favorite,favorite-border,heart-outline|the heart,the heart icon,the like button,the favorite button",
"trash":"trash,delete,trash-can,trash-2,delete-bin|the trash can,the delete icon,the delete button,the bin,the trash icon",
"edit":"edit,pencil,pen,pencil-outline|the pencil,the edit icon,the edit button,the pencil icon",
"home":"home,house|the home button,the home icon,the house icon",
"plus":"plus,add,plus-lg|the plus,the plus button,the add button,the plus icon",
"minus":"minus,subtract,remove,dash-lg|the minus,the minus button,the minus icon",
"close":"x,close,dismiss,x-lg|the x,the close button,the cross,the close icon",
"share":"share,share-2,share-variant,share-network|the share button,the share icon",
"download":"download,arrow-download,file-download|the download button,the download icon",
"upload":"upload,arrow-upload,file-upload|the upload button,the upload icon",
"print":"printer,print|the print button,the printer icon,the printer",
"save":"device-floppy,save,floppy,content-save,floppy-disk|the save button,the save icon,the floppy disk",
"undo":"arrow-back-up,undo,arrow-counterclockwise,arrow-undo,undo-2|the undo button,the undo icon,the undo arrow",
"redo":"arrow-forward-up,redo,arrow-clockwise,arrow-redo,redo-2|the redo button,the redo icon,the redo arrow",
"bold":"bold,format-bold,type-bold,text-b,text-bold|the bold button,the bold icon,the b for bold",
"italic":"italic,format-italic,type-italic,text-italic|the italic button,the italic icon",
"underline":"underline,format-underlined,format-underline,type-underline,text-underline|the underline button,the underline icon",
"left":"align-left,format-align-left,text-left,text-align-left|the align left button,the left align icon",
"center":"align-center,format-align-center,text-center,text-align-center|the center align button,the center text button",
"bullets":"list-bullets,format-list-bulleted,list-ul,text-bullet-list,list-unordered|the bullet list button,the bullet points icon",
"link":"link,link-45deg,link-variant,insert-link|the link icon,the link button,the insert link button",
"image":"photo,image,picture-in-picture,image-outline|the image icon,the picture button,the insert image button",
"clip":"paperclip,attach-file,attach|the paperclip,the attachment icon,the attach button",
"send":"send,paper-plane,paper-plane-tilt|the send button,the send icon,the paper plane",
"mic":"microphone,mic|the microphone,the microphone icon,the mic button",
"camera":"camera,photo-camera,camera-alt|the camera,the camera icon",
"play":"player-play,play,play-arrow,play-fill|the play button,the play icon",
"pause":"player-pause,pause|the pause button,the pause icon",
"next":"player-skip-forward,skip-next,skip-end,skip-forward,next|the next song button,the skip button,the next track button",
"prev":"player-skip-back,skip-previous,skip-start,skip-back,previous|the previous song button,the previous track button",
"shuffle":"arrows-shuffle,shuffle,arrow-shuffle|the shuffle button,the shuffle icon",
"repeat":"repeat,arrow-repeat-all|the repeat button,the loop button",
"volume":"volume,volume-up,volume-high,speaker-high,speaker-2,volume-2|the volume icon,the speaker icon,the mute button",
"full":"maximize,fullscreen,arrows-out,full-screen-maximize|the full screen button,the fullscreen icon",
"star":"star,star-outline|the star,the star icon",
"flag":"flag,flag-outline|the flag,the flag icon",
"calendar":"calendar,calendar-month,calendar-today|the calendar icon,the calendar button",
"clock":"clock,schedule,clock-outline|the clock,the clock icon,the history button",
"mail":"mail,email,envelope,email-outline|the mail icon,the envelope,the email icon",
"phone":"phone,call,telephone|the phone icon,the call button,the telephone icon",
"pin":"map-pin,location-on,geo-alt,map-marker,location,map-pin-line|the location pin,the map pin,the location icon",
"lock":"lock,lock-closed|the lock,the lock icon,the padlock",
"eye":"eye,visibility,eye-outline,view|the eye icon,the show password icon,the eye",
"filter":"filter,funnel,filter-list|the filter button,the filter icon,the funnel",
"sort":"arrows-sort,sort,sort-ascending,arrow-down-up,swap-vert|the sort button,the sort icon",
"grid":"layout-grid,grid-view,grid,view-grid,squares-four,apps|the grid view,the grid icon",
"dots":"dots-vertical,more-vert,three-dots-vertical,more-vertical,ellipsis-vertical,dots-three-vertical|the three dots,the more options button,the three dot menu,the more button",
"dots2":"dots,more-horiz,three-dots,more-horizontal,ellipsis,dots-three|the three dots,the more options button,the ellipsis",
"help":"help,help-circle,question-circle,question,circle-help,question-mark|the help icon,the question mark,the help button",
"info":"info-circle,info,information|the info icon,the information icon",
"refresh":"refresh,arrow-clockwise,refresh-cw,arrow-sync,arrows-clockwise|the refresh button,the reload button,the refresh icon",
"copy":"copy,content-copy,files|the copy button,the copy icon",
"archive":"archive,box-archive|the archive button,the archive icon",
"reply":"arrow-back-up,reply,arrow-reply,arrow-bend-up-left|the reply button,the reply arrow",
"moon":"moon,dark-mode,weather-moon,moon-stars|the dark mode button,the moon icon,the moon",
"globe":"world,globe,language,earth,web|the globe,the language button,the globe icon",
"comment":"message,comment,chat,message-circle,chat-circle|the comment button,the comment icon,the speech bubble",
"thumb":"thumb-up,thumbs-up,hand-thumbs-up,thumb-like|the thumbs up,the like button,the thumbs up icon",
"bookmark":"bookmark,bookmark-border|the bookmark icon,the bookmark button",
"back":"arrow-left,arrow-back|the back button,the back arrow,the arrow to go back",
"zoomin":"zoom-in,magnify-plus,magnifying-glass-plus|the zoom in button,the zoom in icon",
"zoomout":"zoom-out,magnify-minus,magnifying-glass-minus|the zoom out button,the zoom out icon",
"folder":"folder,folder-outline|the folder icon","file":"file,description,file-earmark,document|the file icon",
"crop":"crop,crop-free|the crop tool,the crop icon","brush":"brush,paint-brush,paintbrush|the brush,the brush tool,the paint brush",
"text":"typography,text-fields,type,format-text,text-t|the text tool,the text icon",
"wifi":"wifi,wifi-1,wifi-high|the wifi icon,the wi-fi icon","battery":"battery,battery-full,battery-10|the battery icon"}.items()}
BRAND={"facebook":"facebook","instagram":"instagram","x":"x twitter","youtube":"youtube","linkedin":"linkedin","pinterest":"pinterest","tiktok":"tiktok","github":"github","whatsapp":"whatsapp","reddit":"reddit","discord":"discord","spotify":"spotify","telegram":"telegram"}
APPS={"chrome":"chrome","firefox":"firefox","spotify":"spotify","slack":"slack","visual-studio-code":"visual studio code","discord":"discord","steam":"steam","figma":"figma","whatsapp-icon":"whatsapp","telegram":"telegram","vlc":"vlc","obs":"obs","gimp":"gimp","blender":"blender","dropbox":"dropbox","trello":"trello","notion-icon":"notion","github-icon":"github","microsoft-teams":"teams","skype":"skype","photoshop":"photoshop","adobe-illustrator":"illustrator","signal":"signal","zoom-icon":"zoom","google-drive":"google drive","google-gmail":"gmail","google-calendar":"google calendar","google-maps":"google maps","whatsapp":"whatsapp","opera":"opera","microsoft-edge":"edge","brave":"brave","docker-icon":"docker","postman-icon":"postman","android-icon":"android studio","python":"python","nodejs-icon":"node"}
# field: label choices | what people call it | type | other languages nl,de,fr,es
F={k:v for k,v in {
"email":("Email,Email address,E-mail,Your email,Work email","email,email address,e-mail","email","E-mailadres,E-Mail-Adresse,Adresse e-mail,Correo electrónico"),
"password":("Password,Your password","password","password","Wachtwoord,Passwort,Mot de passe,Contraseña"),
"password2":("Confirm password,Repeat password,Password again","confirm password,repeat password","password","Herhaal wachtwoord,Passwort bestätigen,Confirmer le mot de passe,Confirmar contraseña"),
"first":("First name,Given name","first name","text","Voornaam,Vorname,Prénom,Nombre"),"last":("Last name,Surname,Family name","last name,surname","text","Achternaam,Nachname,Nom,Apellido"),
"name":("Full name,Your name,Name","name,full name","text","Volledige naam,Vollständiger Name,Nom complet,Nombre completo"),"user":("Username,User name,Login","username,user name","text","Gebruikersnaam,Benutzername,Nom d'utilisateur,Usuario"),
"phone":("Phone number,Phone,Mobile,Telephone","phone number,phone,telephone number","text","Telefoonnummer,Telefonnummer,Téléphone,Teléfono"),"street":("Address,Street address,Address line 1","address,street address","text","Adres,Straße,Adresse,Dirección"),
"city":("City,Town,City / Town","city","text","Plaats,Stadt,Ville,Ciudad"),"zip":("ZIP code,Postal code,Postcode,ZIP","zip code,postal code,postcode","text","Postcode,Postleitzahl,Code postal,Código postal"),
"company":("Company,Company name,Organization","company,company name","text","Bedrijf,Firma,Entreprise,Empresa"),"job":("Job title,Role,Position","job title","text","Functie,Position,Poste,Cargo"),
"birth":("Date of birth,Birthday","date of birth,birthday,birth date","date","Geboortedatum,Geburtsdatum,Date de naissance,Fecha de nacimiento"),"website":("Website,Website URL,Homepage","website,website url","text","Website,Webseite,Site web,Sitio web"),
"subject":("Subject,Topic","subject","text","Onderwerp,Betreff,Objet,Asunto"),"message":("Message,Your message,How can we help?","message","area","Bericht,Nachricht,Message,Mensaje"),"comment":("Comment,Comments,Notes,Remarks","comment,comments,notes","area","Opmerking,Kommentar,Commentaire,Comentario"),
"amount":("Amount,Amount (USD),Total amount","amount","text","Bedrag,Betrag,Montant,Importe"),"quantity":("Quantity,Qty","quantity,amount of items","number","Aantal,Menge,Quantité,Cantidad"),"card":("Card number,Credit card number","card number,credit card number","text","Kaartnummer,Kartennummer,Numéro de carte,Número de tarjeta"),
"expiry":("Expiry date,MM / YY,Expiration date","expiry date,expiration date","text","Vervaldatum,Ablaufdatum,Date d'expiration,Fecha de caducidad"),"cvc":("CVC,CVV,Security code","security code,cvc,cvv","text","CVC,Prüfnummer,CVC,CVC"),"coupon":("Coupon code,Discount code,Promo code","coupon code,discount code,promo code","text","Kortingscode,Gutscheincode,Code promo,Código promocional"),
"from":("From,Leaving from,Origin","from,departure","text","Van,Von,De,Desde"),"to":("To,Going to,Destination","to,destination","text","Naar,Nach,À,Hasta"),"checkin":("Check-in,Check in,Arrival","check in date,check-in,arrival date","date","Aankomst,Anreise,Arrivée,Llegada"),"checkout":("Check-out,Check out,Departure","check out date,check-out","date","Vertrek,Abreise,Départ,Salida"),
"title":("Title,Project name,Event title","title","text","Titel,Titel,Titre,Título"),"desc":("Description,Short description,About","description","area","Omschrijving,Beschreibung,Description,Descripción"),"country":("Country,Country / Region","country","select","Land,Land,Pays,País"),"language":("Language,Display language","language","select","Taal,Sprache,Langue,Idioma"),
"size":("Size,Select size","size","select","Maat,Größe,Taille,Talla"),"color":("Color,Colour","color","select","Kleur,Farbe,Couleur,Color"),"currency":("Currency","currency","select","Valuta,Währung,Devise,Moneda"),"category":("Category,Department","category,department","select","Categorie,Kategorie,Catégorie,Categoría"),"gender":("Gender,Title","gender","select","Geslacht,Geschlecht,Genre,Género"),"time":("Time,Start time","time,start time","select","Tijd,Uhrzeit,Heure,Hora"),
"min":("Min,Min price,From $","minimum price,lowest price","text","Min,Min,Min,Mín"),"max":("Max,Max price,To $","maximum price,highest price","text","Max,Max,Max,Máx")}.items()}
OPT={"country":"Netherlands,Germany,France,United States,Spain,Japan","language":"English,Nederlands,Deutsch,Français","size":"S,M,L,XL","color":"Black,White,Blue,Red","currency":"EUR,USD,GBP","category":"All departments,Books,Electronics,Garden,Toys","gender":"Please select,Female,Male,Other","time":"09:00,10:30,14:00"}
VAL={"email":"anna@example.com,info@studio.org","name":"Sam Brouwer,Anna Smith","city":"Utrecht,Berlin,Lyon","amount":"250.00,19.95","quantity":"1,2,10","phone":"+31 6 1234 5678","title":"Summer campaign","company":"Northwind","street":"12 Main Street","user":"sam_b"}
ACT="Save,Save changes,Submit,Send,Continue,Next,Sign in,Log in,Sign up,Create account,Register,Subscribe,Buy now,Add to cart,Checkout,Apply,Update,Delete,Download,Upload,Get started,Learn more,Read more,Contact us,Book now,Try for free,Request a demo,View all,See details,Start free trial,Join now,Donate,Share,Export,Import,New project,Invite,Edit profile,Publish,Preview,Print,Reset,Clear all,Show more,Compare,Order now,Explore,Watch video,Find a store,Track order,Pay now,Confirm,Finish,Generate report,Add user,Create invoice".split(",")
ACT2={"Save":"Opslaan,Speichern,Enregistrer,Guardar","Send":"Versturen,Senden,Envoyer,Enviar","Log in":"Inloggen,Anmelden,Se connecter,Iniciar sesión","Next":"Volgende,Weiter,Suivant,Siguiente","Delete":"Verwijderen,Löschen,Supprimer,Eliminar","Add to cart":"In winkelwagen,In den Warenkorb,Ajouter au panier,Añadir al carrito","Subscribe":"Abonneren,Abonnieren,S'abonner,Suscribirse","Cancel":"Annuleren,Abbrechen,Annuler,Cancelar"}
NAV="Home,Products,Pricing,About,Blog,Contact,Services,Support,Docs,Features,Solutions,Resources,Careers,News,Shop,Women,Men,Kids,Sale,Brands,Gallery,Events,Portfolio,Community,Partners,Download,Company,Customers,Enterprise,Help,FAQ,Store,Courses,Recipes,Travel,Sports,Business,Technology,Health,Science,Music,Movies,Books,Games,Weather,Deals,Gifts,Locations,Reviews,Menu,Order online,Reservations,Team,Press,Investors,Forum".split(",")
SIDE="Dashboard,Inbox,Projects,Tasks,Calendar,Reports,Analytics,Customers,Orders,Invoices,Messages,Files,Settings,Users,Teams,Billing,Integrations,Archive,Drafts,Sent,Starred,Spam,Trash,Library,Playlists,Favorites,Recently played,Downloads,Documents,Pictures,Videos,Desktop,Network,Bluetooth,Display,Sound,Notifications,Privacy,Accounts,Apps,Accessibility,Windows Update,Personalization,Storage,Devices,Time and language,Products,Campaigns,Payments,Security,Profile,Shared with me".split(",")
FN="Anna,Sam,Priya,Omar,Lucas,Emma,Noah,Sofia,Daan,Julia,Wei,Yuki,Carlos,Fatima,Liam,Olivia,Ethan,Mia,Ivan,Nora,Tom,Lisa,Ahmed,Sara,Bram,Eva,Peter,Maria,Kevin,Laura,David,Chloe".split(","); LN="Smith,de Vries,Jansen,Garcia,Müller,Kim,Patel,Brown,Rossi,Novak,Khan,Silva,Dubois,Andersen,Lee,Bakker,Wilson,Tanaka,Costa,Visser,Johnson,Martin,Lopez,Ali".split(",")
THING="Wireless headphones,Running shoes,Coffee maker,Desk lamp,Office chair,Water bottle,Backpack,Yoga mat,Blender,Electric kettle,Garden hose,Phone case,Gaming mouse,Mechanical keyboard,Leather wallet,Winter jacket,Sunglasses,Travel mug,Bluetooth speaker,Smart watch,Cookbook,Cotton T-shirt,Denim jeans,Ceramic vase,Wall clock,Picture frame,Bike helmet,Camping tent,Sleeping bag,Toaster,Air fryer,Robot vacuum,USB-C cable,Laptop stand,Monitor arm,Notebook,Fountain pen,Board game,Puzzle,Candle set,Throw pillow,Wool blanket,Sneakers,Silk scarf,Hiking boots,Tennis racket,Guitar strings,Plant pot".split(",")
HEAD="The best places to visit this spring,How to grow tomatoes at home,Ten tips for better sleep,A short history of the bicycle,Why we moved to a four-day week,Easy pasta recipes for busy nights,New rules for electric scooters,What to pack for a long flight,Learning to play the piano as an adult,The quiet return of film cameras,A beginner's guide to investing,Inside the world's largest library,How cities prepare for heat,Five exercises for a healthy back,Building a tiny house in the woods,The science of good coffee,Training your first puppy,Remote work in numbers,Cheap weekend trips by train,Getting started with watercolor".split(",")
SONG="Midnight Train,Golden Hour,Paper Boats,Ocean Drive,Silent City,Summer Rain,Northern Lights,Broken Compass,Electric Dreams,Slow Morning,Wildflowers,Neon River,Last Dance,Blue Horizon,Echoes,Homeward,Velvet Sky,Falling Leaves".split(",")
DOC="report.pdf,budget 2026.xlsx,notes.txt,presentation.pptx,photo.jpg,contract.docx,invoice 1042.pdf,holiday.png,backup.zip,readme.md,logo.svg,meeting notes.docx,resume.pdf,song.mp3,trailer.mp4,data.csv,draft.docx,scan 003.pdf".split(","); DIR="Invoices,Photos,Projects,Music,Work,Personal,Taxes,Archive,Clients,School,Recipes,Holiday 2025,Screenshots,Design,Backups".split(",")
SECT="Features,Pricing,Frequently asked questions,Our team,Contact,Latest news,Customer reviews,About us,Popular products,How it works,Upcoming events,Related articles,Specifications,Shipping and returns,Newsletter,Billing,Account,General,Appearance,Privacy,Notifications".split(",")
TOG="Dark mode,Notifications,Bluetooth,Wi-Fi,Airplane mode,Night light,Email updates,Two-factor authentication,Auto-save,Location services,Automatic updates,Show previews,Spell check,Sound effects,Private profile,Sync contacts,High contrast,Start on login,Background apps,Read receipts".split(",")
CHK="Remember me,I agree to the terms and conditions,Keep me signed in,Subscribe to our newsletter,Same as billing address,Gift wrap this order,Send me a copy,I am not a robot,Show completed,Free shipping,In stock only,4 stars and up,Include archived,Accept the privacy policy,Save this card".split(",")
RAD="Standard delivery,Express delivery,Pick up in store,Credit card,PayPal,Bank transfer,Monthly,Yearly,One way,Round trip,Personal,Business,Small,Medium,Large,Light,Dark,System default,Public,Private,Everyone,Only me".split(",")
ASK=["Delete this file?|Delete,Cancel","Save changes to document?|Save,Don't save,Cancel","Are you sure you want to leave?|Leave,Stay","Sign out of your account?|Sign out,Cancel","Update available|Update now,Later","Allow notifications?|Allow,Block","Subscribe to our newsletter|Subscribe,No thanks","Your session has expired|Log in again,Close","Remove item from cart?|Remove,Keep","Replace existing file?|Replace,Skip,Cancel","Payment failed|Try again,Change card","Welcome back!|Continue,Switch account","Discard draft?|Discard,Keep editing","Rate this app|Rate now,Not now","Share this document|Copy link,Done"]
LOREM="the of and a to in is you that it he was for on are with as his they at be this from have or by one had not but what all were when we there can an your which their said if do will each about how up out them then she many some so these would other into has more her two like him see time could no make than first been its who now people my made over did down only way find use may water long little very after words called just where most know".split()
# the same words in Chinese, Japanese, Korean, Russian
L2={x.split("|")[0]:x.split("|")[1:] for x in """Home|首页|ホーム|홈|Главная
Products|产品|製品|제품|Продукты
News|新闻|ニュース|뉴스|Новости
Contact|联系我们|お問い合わせ|문의|Контакты
About|关于我们|会社概要|소개|О нас
Services|服务|サービス|서비스|Услуги
Support|支持|サポート|지원|Поддержка
Blog|博客|ブログ|블로그|Блог
Shop|商城|ショップ|쇼핑|Магазин
Help|帮助|ヘルプ|도움말|Помощь
Download|下载|ダウンロード|다운로드|Скачать
Careers|招聘|採用情報|채용|Вакансии
Events|活动|イベント|이벤트|События
Sports|体育|スポーツ|스포츠|Спорт
Music|音乐|音楽|음악|Музыка
Movies|电影|映画|영화|Фильмы
Books|图书|本|도서|Книги
Games|游戏|ゲーム|게임|Игры
Weather|天气|天気|날씨|Погода
Travel|旅游|旅行|여행|Путешествия
Technology|科技|テクノロジー|기술|Технологии
Business|财经|ビジネス|비즈니스|Бизнес
Health|健康|健康|건강|Здоровье
Science|科学|科学|과학|Наука
Community|社区|コミュニティ|커뮤니티|Сообщество
Reviews|评论|レビュー|리뷰|Отзывы
Deals|优惠|セール|특가|Акции
Women|女装|レディース|여성|Женщинам
Men|男装|メンズ|남성|Мужчинам
Kids|儿童|キッズ|키즈|Детям
Menu|菜单|メニュー|메뉴|Меню
Log in|登录|ログイン|로그인|Войти
Sign in|登录|サインイン|로그인|Войти
Sign up|注册|新規登録|회원가입|Регистрация
Register|注册|登録|등록|Регистрация
Create account|创建账户|アカウント作成|계정 만들기|Создать аккаунт
Submit|提交|送信|제출|Отправить
Send|发送|送信する|보내기|Отправить
Save|保存|保存|저장|Сохранить
Cancel|取消|キャンセル|취소|Отмена
Delete|删除|削除|삭제|Удалить
Edit|编辑|編集|편집|Изменить
Next|下一步|次へ|다음|Далее
Back|返回|戻る|뒤로|Назад
Continue|继续|続ける|계속|Продолжить
Confirm|确认|確認|확인|Подтвердить
Learn more|了解更多|詳しく見る|더 알아보기|Подробнее
Read more|阅读更多|続きを読む|더 보기|Читать далее
View all|查看全部|すべて見る|전체 보기|Смотреть все
Add to cart|加入购物车|カートに入れる|장바구니 담기|В корзину
Buy now|立即购买|今すぐ購入|바로 구매|Купить
Details|详情|詳細|상세|Детали
Subscribe|订阅|購読|구독|Подписаться
Share|分享|共有|공유|Поделиться
Upload|上传|アップロード|업로드|Загрузить
Print|打印|印刷|인쇄|Печать
Contact us|联系我们|お問い合わせはこちら|문의하기|Связаться с нами
Settings|设置|設定|설정|Настройки
Inbox|收件箱|受信トレイ|받은편지함|Входящие
Calendar|日历|カレンダー|캘린더|Календарь
Files|文件|ファイル|파일|Файлы
Messages|消息|メッセージ|메시지|Сообщения
Orders|订单|注文|주문|Заказы
Users|用户|ユーザー|사용자|Пользователи
Reports|报告|レポート|보고서|Отчёты
Pictures|图片|ピクチャ|사진|Изображения
Videos|视频|ビデオ|동영상|Видео
Documents|文档|ドキュメント|문서|Документы
Downloads|下载内容|ダウンロード|다운로드|Загрузки
Notifications|通知|通知|알림|Уведомления
Profile|个人资料|プロフィール|프로필|Профиль
Security|安全|セキュリティ|보안|Безопасность
Privacy|隐私|プライバシー|개인정보|Конфиденциальность
Privacy policy|隐私政策|プライバシーポリシー|개인정보 처리방침|Политика конфиденциальности
Terms|条款|利用規約|이용약관|Условия
Remember me|记住我|ログイン状態を保持|로그인 상태 유지|Запомнить меня
Dark mode|深色模式|ダークモード|다크 모드|Тёмная тема
FAQ|常见问题|よくある質問|자주 묻는 질문|Вопросы и ответы
Pricing|价格|料金|요금|Цены
Features|功能|機能|기능|Возможности
Sale|特卖|セール|세일|Распродажа
Company|公司|会社情報|회사|Компания
Today|今天|今日|오늘|Сегодня
Accept|接受|同意する|동의|Принять
Accept all|全部接受|すべて同意|모두 동의|Принять все
OK|确定|OK|확인|ОК
Close|关闭|閉じる|닫기|Закрыть""".split("\n")}
LET=["的一是了我不人在他有这个上们来到时大地为子中你说生国年着就那和要她出也得里后自以会家可下而过天去能对小多然于心学么之都好看起发当没成只如事把还用第样道想作种开美总从无情己面最女但现前些所同日手又行意动方期它头经长儿回位分爱老因很给名法间斯知世什两次使身者被高已亲其进此话常与活正感","のにはをがとでたしていますするれるなこそあかもりらきくけさつよめやまみ日本人年大出会中国生東京行上分間時前後気新聞話読書語学校社員電車駅店","가나다라마바사아자하고이그를은는에서로도한의시지기대정부일수상동전화사람들우리나라여행음식학교영화음악시간오늘내일","и в не на я быть он с что а по это она этот к но они мы весь который из у то за свой весь год от так о для ты же все тот мочь вы человек такой его сказать только или ещё бы себя один как уже до время если сам когда другой вот говорить наш мой знать стать при чтобы дело жизнь кто первый очень два день".split()]
ORD=["first","second","third","fourth","fifth","sixth","seventh","eighth","ninth","tenth","eleventh","twelfth"]; SEARCH_L=["Zoeken,Zoek","Suchen,Suche","Rechercher,Recherche","Buscar","Cerca","Szukaj","検索","搜索","Pesquisar","Sök"]
FONTS="Roboto,Open Sans,Lato,Noto Sans,Ubuntu,Inter,Montserrat,Cantarell,Carlito,Liberation Sans,DejaVu Sans,Noto Serif,Liberation Serif,Caladea,Arial,sans-serif,serif,Verdana".split(",")+("Segoe UI,Segoe UI,Calibri,Georgia,Tahoma,Trebuchet MS,Cambria,Candara,Corbel,Bahnschrift,Times New Roman".split(",") if os.name=="nt" else [])
class Set:
    def __init__(s):
        s.p={}
        for p in "tabler bi mdi lucide ph fluent ic carbon ri".split(): d=json.load(open(f"{ICONS}/{p}/icons.json")); s.p[p]=(d["icons"],d.get("aliases",{}),d.get("width",24),d.get("height",24))
        for p in ("logos","simple-icons"): d=json.load(open(f"{ICONS}/{p}/icons.json")); s.p[p]=(d["icons"],d.get("aliases",{}),d.get("width",24),d.get("height",24))
        s.img=["file:///"+os.path.abspath(x).replace("\\","/").lstrip("/") for x in sorted(glob.glob(IMG+"/*.jpg"))]
    def svg(s,p,names,size,style=""):
        I,A,w,h=s.p[p]
        for n in names:
            for m in (n,n+"-24-regular",n+"-20-regular","baseline-"+n,"outline-"+n,n+"-line",n+"-outline",n+"-fill"):
                a=A.get(m); x=I.get(a["parent"] if a else m)
                if x: return f'<svg viewBox="{x.get("left",0)} {x.get("top",0)} {x.get("width",w)} {x.get("height",h)}" style="height:{size}px;width:{round(size*x.get("width",w)/x.get("height",h),1)}px;flex:none;display:block;{style}">{x["body"]}</svg>'
class Page(Web):
    THING,HEAD,CHK,ORD,DOC=THING,HEAD,CHK,ORD,DOC
    def __init__(s,r,I): s.r,s.I=r,I; s.e=[]; s.no=[]; s.has=set(); s.pack=r.choice("tabler bi mdi lucide ph fluent ic carbon ri".split()); s.lang=r.choice([None]*7+[0,1,2,3]); s.css=""; s.l2=r.choice([0,0,1,1,2,3]) if s.lang is None and r.random()<.17 else None
    # words
    def lab(s,x,*kinds,bare=True):
        """ways to name something by the text on it"""
        l=x.lower(); o=[]
        for k in kinds: o+=[f'the "{x}" {k}',f'the "{l}" {k}',f"the {l} {k}",f"the {x} {k}"]
        return o+([f'"{x}"',f'"{l}"',l] if bare else [])
    def el(s,tag,p,inner="",a="",t="",st=""):
        """a part that can be asked for"""
        if not p: return f'<{tag} {a} style="{st}">{inner}</{tag}>'
        if s.l2 is not None and t in L2 and H(t) in inner: y=L2[t][s.l2]; inner=inner.replace(H(t),y); p=[q.replace(f'"{t}"',f'"{y}"').replace(f'"{t.lower()}"',f'"{y}"') for q in p]; t=y
        s.e.append(dict(p=list(dict.fromkeys(p)),t=t)); return f'<{tag} data-i="{len(s.e)-1}" {a} style="{st}">{inner}</{tag}>'
    def svg(s,k,size=None,st=""):
        n=SIGN[k][0]; return s.I.svg(s.pack,n,size or s.isz,st) or next((x for p in ("tabler","mdi","ph","ic") if (x:=s.I.svg(p,n,size or s.isz,st))),"")
    def sign(s,k,near="",size=None,cls="ib",extra=(),st="",badge=False,top=False):
        """a button with only a picture. near: the thing it belongs to"""
        s.has.add(k); p=SIGN[k][1]+(TOP if top else SG).get(k,SG.get(k,[]))
        if near: n=near.lower(); p=SIGN[k][1]; p=[f"{x} {w} {n}" for x in p[:4] for w in ("for","next to","of")]+[f"{p[0]} in the row of {n}",f"{p[1]} for \"{near}\""]+[x.format(n) for x in SN.get(k,[])]
        return s.el("button",p+list(extra),s.svg(k,size)+(f'<i class="bdg">{s.r.randint(1,12)}</i>' if badge else ""),f'class="{cls}"',st=st)
    def btn(s,x,cls="b",near="",icon=None,extra=()):
        y=x
        if s.lang is not None and x in ACT2: y=ACT2[x].split(",")[s.lang]
        p=s.lab(y,"button")+([f"the {x.lower()} button"]*2 if y!=x else [])+GO.get(x,[])
        if near: p=[f"{q} {w} {near.lower()}" for q in s.lab(y,"button",bare=False)[:3] for w in ("for","of","next to")]+[q.format(near.lower()) for q in BN.get(x,[])]
        return s.el(s.r.choice(["button","a"]) if cls!="b" else "button",p+list(extra),(s.svg(icon,16) if icon else "")+f"<span>{H(y)}</span>",f'class="{cls}"',y)
    def head(s):
        if s.l2 is None: return s.r.choice(HEAD)
        return (" " if s.l2==3 else "").join(s.r.choice(LET[s.l2]) for _ in range(s.r.randint(3,5) if s.l2==3 else s.r.randint(5,16)))
    def words(s,a,b):
        if s.l2 is not None: return "".join((" " if s.l2>1 else "").join(s.r.choice(LET[s.l2]) for _ in range(s.r.randint(5,14)))+("。" if s.l2<2 else ". ") for _ in range(max(1,b//8)))
        return " ".join(s.r.choice(LOREM) for _ in range(s.r.randint(a,b))).capitalize()+"."
    def pic(s,st): return f'<div style="background:url({s.r.choice(s.I.img)}) center/cover;{st}"></div>' if s.I.img else f'<div style="background:linear-gradient(45deg,{s.c1},{s.c2});{st}"></div>'
    def person(s): return f"{s.r.choice(FN)} {s.r.choice(LN)}"
    # parts
    def search(s,main=False):
        """the field, with or without its button; or only the magnifier"""
        r=s.r; s.has.add("search"); L=r.choice(SEARCH_L).split(",") if s.lang is not None or r.random()<.08 else None; what=r.choice(["","","products","jobs","recipes","articles","files","messages","people","songs","docs","the site","movies","books","houses","contacts"])
        if not main and r.random()<.2: s.no+=["the search field","the search box","the search bar","the search input","where you type a search"]*2; s.has.add("sf"); return s.sign("search")
        s.has.add("sf"); ph=(L[0]+r.choice(["","...","…"])) if L else r.choice([f"Search {what}".strip(),f"Search {what}".strip()+r.choice(["...","…"]),"Search","What are you looking for?",f"Find {what or 'anything'}","Type to search","","Search or type a command","Enter keywords","Keyword, title or company","Search by name","Ask anything","I'm looking for..."])
        n=["field","box","bar","input","input field","text field","input box","text box"]; p=[f"the search {k}" for k in n]+["the search field","the search bar","the search box","where you type a search","the box to type a search in","the field to search in","the input field to search","to enter a search term","to type a search","to type what I am looking for","to enter keywords","to search"]
        if ph: q=ph.rstrip(".…"); p+=[f'the "{q}" {r.choice(n)}',f"the {q.lower()} field",f"the box that says {q.lower()}"]
        if what and not L: p+=[f"the {what} search field",f"the field to search {what}",f"to search for {what}"]
        if main: p+=["the big search field","the main search field"]
        st=r.choice(["after","after","join","in","in","inl","none","plain","drop"]); w=r.randint(*((320,640) if main else (150,360))); h=s.h+(r.choice([4,8,14]) if main else 0); val=f'value="{H(r.choice(THING).lower())}"' if r.random()<.08 else ""
        def f(x="",rad=""): return s.el("input",p,"",f'class="i" type="text" placeholder="{H(ph)}" {val}',"search",f"width:{w}px;height:{h}px;{rad}{x}")
        g=["the search button","the magnifying glass","the search icon","the button to search","the magnifying glass button","to start the search","to run the search","to see the search results"]
        def go(cls,st=""):
            if r.random()<.55: x=L[-1] if L else r.choice(["Search","Search","Search","Go","Find","SEARCH","Find jobs","Submit"]); return s.el("button",["the search button","the button to start the search","the button next to the search field","to start the search","to run the search","to see the search results"]+s.lab(x,"button"),H(x),f'class="{cls}"',x,f"height:{h}px;{st}")
            return s.el("button",g+["the button next to the search field"],s.svg("search"),f'class="{cls}"',"",f"height:{h}px;{st}")
        if st=="after": return f'<div class="row" style="gap:{r.choice([4,8,12])}px">{f()}{go("b" if r.random()<.6 else "b2")}</div>'
        if st=="join": return f'<div class="row" style="gap:0">{f(rad="border-top-right-radius:0;border-bottom-right-radius:0;")}{go("b","border-radius:0 8px 8px 0;margin:0")}</div>'
        if st=="drop": return f'<div class="row" style="gap:0">{s.el("select",["the dropdown next to the search field","the category dropdown","the all categories menu"],"<option>"+r.choice(["All","All categories","Everything","Products"]),"class=i",st=f"width:auto;height:{h}px")}{f()}{go("b")}</div>'
        if st in("in","inl"): pos="right:8px" if st=="in" else "left:8px"; pad="padding-right:34px;" if st=="in" else "padding-left:34px;"; return f'<div style="position:relative;width:{w}px">{f(pad)}{s.el("span",g+["the magnifying glass in the search field"] if r.random()<.6 else [],s.svg("search",16),"","",f"position:absolute;{pos};top:{h//2-8}px;color:{s.mut}")}</div>'
        return f()
    def field(s,k,style):
        r=s.r; lab,say,ty,tr=F[k]; s.has.add("f:"+k); L=tr.split(",")[s.lang] if s.lang is not None else r.choice(lab.split(",")); say=say.split(","); n=["field","box","input","input field","text field","text box"] if ty!="select" else ["dropdown","menu","select box","drop down list","field"]; p=[]
        for x in say: p+=[f"the {x} {q}" for q in n]+[f"the field for the {x}",f"the box to enter the {x}"] if ty!="select" else [f"the {x} {q}" for q in n]+[f"the list to choose a {x}"]
        p+=[f'the "{L}" {n[0]}',f'the "{L}" {r.choice(n)}',f"the {L.lower()} {n[0]}"]+FG.get(k,[]); w=s.fw if ty!="area" else max(s.fw,300); ph=f'placeholder="{H(L if style=="in" else r.choice(["","",L,"Enter "+say[0],"e.g. "+VAL[k].split(",")[0] if k in VAL else ""]))}"'; v=f'value="{H(r.choice(VAL[k].split(",")))}"' if k in VAL and r.random()<.2 else ""
        if ty=="select": x=s.el("select",p,"".join(f"<option>{o}" for o in r.sample(OPT[k].split(","),3)),"class=i",L,f"width:{w}px;height:{s.h}px")
        elif ty=="area": x=s.el("textarea",p,"",f"class=i {ph}",L,f"width:{w}px;height:{r.randint(60,130)}px")
        elif ty=="number" and r.random()<.6: x=f'<div class="row" style="gap:0">{s.sign("minus",extra=["the button to lower the quantity","the button to decrease the amount"])}{s.el("input",p,"",f"class=i value={r.randint(1,9)}",L,f"width:56px;height:{s.h}px;text-align:center")}{s.sign("plus",extra=["the button to raise the quantity","the button to increase the amount"])}</div>'
        else:
            x=s.el("input",p,"",f'class="i" type="{ty if ty in("password","date","number") else "text"}" {ph} {v}',L,f"width:{w}px;height:{s.h}px")
            if k=="password" and r.random()<.35: x=f'<div style="position:relative;width:{w}px">{x}{s.el("span",SIGN["eye"][1]+["the icon to show the password","the button to show the password"],s.svg("eye",16),"","",f"position:absolute;right:8px;top:{s.h//2-8}px")}</div>'
            elif ty=="date" and r.random()<.3: s.has.add("calendar")
        star=' <b style="color:#d33">*</b>' if r.random()<.2 else ""
        if style=="in": return f'<div style="margin:{s.gap}px 0">{x}</div>'
        if style=="left": return f'<div class="row" style="margin:{s.gap}px 0"><label style="width:150px;text-align:{s.la}">{H(L)}{star}</label>{x}</div>'
        return f'<div style="margin:{s.gap}px 0"><label style="display:block;margin-bottom:4px">{H(L)}{star}</label>{x}</div>'
    def check(s,x):
        l=x.lower(); s.has.add("c:"+x); box=s.el("input",s.lab(x,"checkbox",bare=False)+[f"the checkbox next to {l}",f"the box next to {l}",f'the checkbox for "{x}"',f"the {l} box",f'"{x}"',l,f"to tick {l}",f"to check {l}"]+CH.get(x,[]),"",f'type="checkbox" {"checked" if s.r.random()<.4 else ""}',x,f"width:{s.cb}px;height:{s.cb}px;accent-color:{s.c1};flex:none;margin:0"); return f'<div class="row" style="margin:{s.gap}px 0;gap:8px">{box}<span>{H(x)}</span></div>'
    def radio(s,n): return "".join(f'<div class="row" style="margin:{s.gap//2+2}px 0;gap:8px">{s.el("input",s.lab(x,"option","radio button",bare=False)+[f"the circle next to {x.lower()}",x.lower(),chr(34)+x+chr(34),f"to choose {x.lower()}",f"to select {x.lower()}",f"to pick {x.lower()}"],"",f"type=radio name=g {chr(32)+chr(99)+chr(104)+chr(101)+chr(99)+chr(107)+chr(101)+chr(100) if i==0 else str()}",x,f"width:{s.cb}px;height:{s.cb}px;accent-color:{s.c1};margin:0")}<span>{H(x)}</span></div>' for i,x in enumerate(s.r.sample(RAD,n)))
    def toggle(s,x,w=None):
        on=s.r.random()<.5; l=x.lower(); k=s.el("div",s.lab(x,"switch","toggle",bare=False)+[f"the switch next to {l}",f"the toggle for {l}",f"to turn {'off' if on else 'on'} {l}",f"to {'disable' if on else 'enable'} {l}",f"to switch {'off' if on else 'on'} {l}",f"the {l} slider",f'"{x}"',l],f'<div style="width:{s.tg-6}px;height:{s.tg-6}px;border-radius:50%;background:{"#fff" if on else s.mut};position:absolute;top:2px;{"right" if on else "left"}:3px"></div>',"",x,f"position:relative;width:{s.tg*2-4}px;height:{s.tg}px;box-sizing:border-box;border-radius:{s.tg}px;flex:none;border:1px solid {s.c1 if on else s.mut};background:{s.c1 if on else 'transparent'}"); return f'<div class="row card" style="justify-content:space-between;padding:{s.gap+4}px 14px;margin:4px 0;{f"width:{w}px" if w else ""}"><div><div>{H(x)}</div>{f"<small>{s.words(3,8)}</small>" if s.r.random()<.4 else ""}</div>{k}</div>'
    def slider(s,x): l=x.lower(); s.has.add("slider:"+l); return f'<div class="row" style="margin:{s.gap}px 0"><label style="min-width:80px">{H(x)}</label>{s.el("input",[f"the {l} slider",f"the {l} bar",f"the slider for the {l}",f"to change the {l}",f"to adjust the {l}",f"to set the {l}"],"",f"type=range value={s.r.randint(5,95)}",x,f"width:{s.r.randint(140,300)}px;accent-color:{s.c1}")}</div>'
    def form(s):
        r=s.r; sets=[["email","password"],["user","password"],["first","last","email","password","password2"],["name","email","subject","message"],["street","city","zip","country"],["card","expiry","cvc"],["name","company","job","phone","email"],["from","to","checkin","checkout"],["title","desc","category","time"],["language","currency","country"],["first","last","birth","gender","phone"],["amount","currency","comment"],["size","color","quantity"],["min","max","category"],["title","website","desc"]]
        ks=list(dict.fromkeys(r.choice(sets)+(r.sample(list(F),r.randint(0,3))))); st=r.choice(["top","top","left","in"]); b=[s.field(k,st) for k in ks]
        if r.random()<.35 and len(b)>3: b=[f'<div class="row" style="gap:14px;align-items:flex-end">{x}{y}</div>' for x,y in zip(b[::2],b[1::2])]+(b[-1:] if len(b)%2 else [])
        if r.random()<.5: b.append(s.check(r.choice(CHK)))
        if r.random()<.25: b.append(s.radio(r.randint(2,4)))
        a=r.choice([["Log in"],["Sign in"],["Sign up"],["Save","Cancel"],["Submit","Reset"],["Continue"],["Send"],["Next","Back"],["Create account"],["Pay now"],["Apply","Clear all"],["Confirm","Cancel"]]); b.append(f'<div class="row" style="margin-top:{s.gap+6}px;gap:10px">'+"".join(s.btn(x,"b" if i==0 else "b2") for i,x in enumerate(a))+"</div>")
        if "password" in ks and r.random()<.6: x=r.choice(["Forgot password?","Forgot your password?","Reset password"]); b.append(s.el("a",s.lab(x.rstrip("?"),"link")+["the link for a forgotten password"],x,"class=l",x))
        if r.random()<.3: x=r.choice(["Create an account","Already have an account? Log in","Need help?","Terms of service","Privacy policy"]); b.append("<br>"+s.el("a",s.lab(x,"link"),x,"class=l",x))
        if r.random()<.2: b+=[s.slider(r.choice(["Volume","Brightness","Price","Opacity","Zoom"]))]
        h=r.choice(["Sign in","Contact us","Your details","Shipping address","Payment","New event","Account settings","Create your account","Book a trip","Filters"]); return f'<div class="card" style="padding:{r.randint(12,30)}px"><h3>{h}</h3>{"".join(b)}</div>'
    def table(s):
        r=s.r; n=r.randint(3,9); kind=r.choice(["person","doc","thing","inv"]); rows=list(dict.fromkeys({"person":s.person,"doc":lambda:r.choice(DOC),"thing":lambda:r.choice(THING),"inv":lambda:f"Invoice {r.randint(1000,1099)}"}[kind]() for _ in range(n))); col=["Name"]+r.sample(["Status","Date","Amount","Owner","Role","Size","Due date","Priority","Type","Last login"],r.randint(1,4)); ck=r.random()<.4; mode=r.choice(["icons","icons","text","dots","none"]); A=r.sample(["edit","trash","eye","download","copy","share","star","archive"],r.randint(1,3)); B=r.sample(["Edit","Delete","View","Open","Remove","Approve","Download","Details","Pay"],r.randint(1,2)); cell={"Status":["Active","Paid","Pending","Overdue","Done","Draft"],"Date":["12 Jan 2026","3 Feb 2026","28 Nov 2025"],"Amount":["$120.00","$89.50","€1,240"],"Owner":FN,"Role":["Admin","Editor","Viewer"],"Size":["24 KB","1.2 MB","830 KB"],"Due date":["Tomorrow","5 March","Friday"],"Priority":["High","Low","Medium"],"Type":["PDF","Image","Folder"],"Last login":["2 hours ago","Yesterday","Never"]}
        o="<tr>"+("<th></th>" if ck else "")+"".join("<th>"+s.el("span",s.lab(c,"column",bare=False)+[f"the {c.lower()} column header",f"to sort by {c.lower()}",f"to sort the list by {c.lower()}",f"to order the table by {c.lower()}"],c,"",c)+"</th>" for c in col)+("<th></th>" if mode!="none" else "")+"</tr>"
        for i,x in enumerate(rows):
            l=x.lower(); o+="<tr>"; o+="<td>"+s.el("input",[f"the checkbox for {l}",f"the checkbox next to {l}",f"the box in front of {l}"],"","type=checkbox",x,f"width:{s.cb}px;height:{s.cb}px;margin:0")+"</td>" if ck else ""
            o+="<td>"+s.el("a" if r.random()<.5 else "span",[f'"{x}"',l,f"the {l} row",f'the row with "{x}"']+([f"the {ORD[i]} row"] if i<10 else [])+([f"the {l} file"] if kind=="doc" else []),H(x),"class=l" if r.random()<.5 else "",x)+"</td>"+"".join(f"<td>{s.tx([f'the {c.lower()} of {l}',f'the {c.lower()} for {l}'],r.choice(cell[c]))}</td>" for c in col[1:])
            if mode=="icons": o+='<td><div class="row" style="gap:6px">'+"".join(s.sign(a,x,16) for a in A)+"</div></td>"
            if mode=="dots": o+="<td>"+s.sign(r.choice(["dots","dots2"]),x,16)+"</td>"
            if mode=="text": o+='<td><div class="row" style="gap:8px">'+"".join(s.btn(a,r.choice(["b2","l"]),x) for a in B)+"</div></td>"
            o+="</tr>"
        s.has|=set(A)|{"dots","dots2"}; y=s.person() if kind=="person" else r.choice(THING)
        if y not in rows: s.no+=[f"the delete button for {y.lower()}",f"the checkbox next to {y.lower()}",f'"{y}"']
        return f'<div class="card" style="padding:8px"><table>{o}</table></div>'
    def cards(s):
        r=s.r; n=r.choice([3,4,4,5,6]); T=r.sample(THING,n); w=r.randint(150,250); a=r.choice([["Add to cart"],["Buy now"],["View details"],["Add to cart","Details"],[]]); hr=r.random()<.4; o=""; noun=r.choice(["product","item"])
        for i,t in enumerate(T):
            l=t.lower(); inner=(f'<div style="position:relative">{s.pict([f"the picture of the {l}",f"the photo of the {l}",f"the {l} picture"],f"height:{r.randint(90,170)}px")}'+(f'<div style="position:absolute;right:6px;top:6px">{s.sign("heart",t,18)}</div>' if hr else "")+"</div>")+f'<div style="padding:10px">{s.el("a",[chr(34)+t+chr(34),l,f"the {l} link",f"to see more about the {l}",f"to open the {l} page"],t,"class=t",t)}<div style="margin:6px 0">{s.tx([f"the price of the {l}",f"how much the {l} costs"],f"${r.randint(5,300)}.{r.choice(['00','99','50'])}","font-weight:700")}</div><div class="row" style="gap:6px;flex-wrap:wrap">{"".join(s.btn(x,"b" if j==0 else "b2",t) for j,x in enumerate(a))}</div></div>'
            o+=s.el("div",[f"the {l} card",f"the {l} {noun}"]+([f"the {ORD[i]} {noun}",f"the {ORD[i]} card"] if i<10 else [])+(["the last "+noun] if i==n-1 else []),inner,"class=card",t,f"width:{w}px;overflow:hidden")
        return f'<div class="row" style="gap:{r.randint(8,24)}px;flex-wrap:{r.choice(["nowrap","wrap"])};align-items:flex-start">{o}</div>'
    def results(s):
        r=s.r; noun=r.choice(["result","result","article","video","story","post"]); n=r.randint(3,6); T=list(dict.fromkeys(s.head() for _ in range(n))); n=len(T); im=noun=="video" or r.random()<.4; o=""
        for i,t in enumerate(T):
            p=[f'"{t}"',t.lower(),f"the {ORD[i]} {noun}",f"the {ORD[i]} link",(f"the {noun} about {' '.join(t.lower().split()[-3:])}" if s.l2 is None else f"the {noun} with the title '{t}'"),f'the {noun} "{t}"']+(["the last "+noun] if i==n-1 else [])+([f"the top {noun}"] if i==0 else [])+[f"to {dict(video='watch',result='open').get(noun,'read')} the {ORD[i]} {noun}"]; a=s.el("a",p,H(t),"class=t",t,f"font-size:{r.choice([16,18,20])}px;color:{s.c1}"); o+=f'<div class="row" style="gap:14px;margin:{s.gap+4}px 0;align-items:flex-start">{s.pict([f"the picture of the {ORD[i]} {noun}",f"the thumbnail of the {ORD[i]} {noun}",f"the picture next to the {ORD[i]} {noun}"],"width:150px;height:88px;flex:none") if im else ""}<div>{a}<div style="color:{s.mut};margin-top:4px;max-width:640px">{s.el("span",[f"the text under the {ORD[i]} {noun}",f"the description of the {ORD[i]} {noun}"],s.words(10,28))}</div></div></div>'
        return f"<div>{o}</div>"+(s.pages() if r.random()<.6 else "")
    def pages(s):
        r=s.r; k=r.randint(1,5); n=k+r.randint(2,4); nx=r.choice(["Next","›","»","→","Next page"]); pv=r.choice(["Previous","‹","«","←","Prev"]); return '<div class="row" style="gap:4px;margin:12px 0">'+s.el("a",["the previous page button","the previous page","to go to the previous page"]+(s.lab(pv,"button") if len(pv)>1 else []),pv,"class=b2",pv)+"".join(s.el("a",[f"page {i}",f"page number {i}",f"the {i} button",f'"{i}"',f"to go to page {i}",f"to see page {i}",f"to jump to page {i}"],str(i),f'class="{"b" if i==k else "b2"}"',f"page {i}") for i in range(max(1,k-2),n+1))+s.el("a",["the next page button","the next page","to go to the next page","to see more results","to see the next results"]+(s.lab(nx,"button") if len(nx)>1 else []),nx,"class=b2",nx)+"</div>"
    def tools(s):
        r=s.r; k=r.sample([x for x in SIGN if x not in("search","user","cart","folder","file","wifi","battery","close","menu","dots2","reply","thumb")],r.randint(5,14)); return f'<div class="row card" style="gap:{r.choice([2,4,8])}px;padding:4px 8px;margin-bottom:8px;flex-wrap:wrap">'+"".join(s.sign(x) for x in k)+(s.el("select",["the font dropdown","the font menu","the font list","to change the font","to choose another font"],"<option>"+r.choice(["Arial","Calibri","Georgia"]),"class=i",st="width:110px;height:28px")+s.el("select",["the font size dropdown","the text size menu","the font size box","to change the font size","to make the text bigger or smaller"],f"<option>{r.choice([10,11,12,14,18])}","class=i",st="width:58px;height:28px") if r.random()<.35 else "")+"</div>"
    def tabs(s):
        r=s.r; x=r.sample(SECT+NAV,r.randint(3,6)); return '<div class="row" style="gap:0;border-bottom:1px solid %s;margin-bottom:12px">%s</div>'%(s.line,"".join(s.el("a",s.lab(t,"tab")+go(t)+[f"to switch to the {t.lower()} tab"],t,"",t,f"padding:10px 16px;{f'border-bottom:3px solid {s.c1};font-weight:600' if i==0 else f'color:{s.mut}'}") for i,t in enumerate(dict.fromkeys(x))))
    def fold(s):
        q=["What is your return policy?","How long does shipping take?","Can I change my order?","Do you ship abroad?","How do I reset my password?","Is there a free plan?","Which payment methods do you accept?","How can I contact support?"]; return "".join(s.el("div",[f'"{x}"',x.rstrip("?").lower(),f'the question "{x}"',f'to expand "{x}"',f"to see the answer to {x.rstrip('?').lower()}",f"to read the answer to the question {x.rstrip('?').lower()}"],f'<span>{x}</span><span>{s.r.choice(["+","▾","›"])}</span>',"class='row card'",x,"justify-content:space-between;padding:12px 16px;margin:6px 0") for x in s.r.sample(q,s.r.randint(3,5)))
    def month(s):
        r=s.r; m=r.choice("January,February,March,April,May,June,July,August,September,October,November,December".split(",")); off=r.randint(0,6); c=r.randint(30,60); s.has.add("calendar"); d="".join(f'<div style="width:{c}px;height:{c*3//4}px"></div>' for _ in range(off))+"".join(s.el("div",[f"{m.lower()} {i}",f"day {i}",f"the {i}{'th' if 10<i<14 else {1:'st',2:'nd',3:'rd'}.get(i%10,'th')}",f"{m} {i}",f"the {i}{'th' if 10<i<14 else {1:'st',2:'nd',3:'rd'}.get(i%10,'th')} of {m}"],str(i),"",f"{m} {i}",f"width:{c}px;height:{c*3//4}px;display:flex;align-items:center;justify-content:center;border-radius:{s.rad}px;{f'background:{s.c1};color:#fff' if i==9 else ''}") for i in range(1,r.choice([29,31,32])))
        return f'<div class="card" style="padding:12px;width:{c*7+24}px"><div class="row" style="justify-content:space-between">{s.el("button",["the arrow to the previous month","the previous month","the previous month button"],"‹","class=ib")}<b>{m} 2026</b>{s.el("button",["the arrow to the next month","the next month","the next month button"],"›","class=ib")}</div><div class="row" style="flex-wrap:wrap;gap:0">{"".join(f"<div style=width:{c}px;text-align:center;color:{s.mut}>{x}</div>" for x in "MTWTFSS")}{d}</div></div>'
    def files(s):
        r=s.r; X=[(x,1) for x in r.sample(DIR,r.randint(2,6))]+[(x,0) for x in r.sample(DOC,r.randint(2,8))]; w=r.randint(84,130); z=r.randint(36,64)
        return '<div class="row" style="flex-wrap:wrap;gap:10px;align-items:flex-start">'+"".join(s.el("div",([f"the {x.lower()} folder",f'the "{x}" folder',f"the folder called {x.lower()}",f"to open the {x.lower()} folder",f"to see what is in the {x.lower()} folder"] if d else [f"the {x.lower()} file",f"the file {x.lower()}",f'the "{x}" file',x.lower()])+[f'"{x}"'],f'<div style="color:{"#e9b949" if d else s.mut};display:flex;justify-content:center">{s.svg("folder" if d else "file",z)}</div><div>{H(x)}</div>',"",x,f"width:{w}px;text-align:center;padding:6px;overflow:hidden") for x,d in X)+"</div>"
    def board(s):
        r=s.r; C=r.choice([["To do","Doing","Done"],["Backlog","In progress","Review","Done"],["Ideas","Planned","Shipped"],["New","Contacted","Won","Lost"]]); T=r.sample(["Write tests","Fix login bug","Design logo","Call supplier","Update website","Prepare slides","Order supplies","Plan sprint","Review contract","Clean database","Book venue","Send invoices","Translate page","Record demo","Hire designer"],12); o=""
        for c in C:
            k=[T.pop() for _ in range(r.randint(0,3)) if T]; l=c.lower(); o+=s.el("div",[f"the {l} column",f'the "{c}" column',f"the {l} list"],f"<b>{c}</b>"+"".join(s.el("div",[f"the {t.lower()} card",f'the "{t}" card',f"the {t.lower()} task",t.lower(),f'"{t}"'],t,"class=card",t,"padding:10px;margin:8px 0") for t in k)+(s.el("a",[f"the add card button in {l}",f"to add a card to {l}",f"the add a card link in the {l} column"],"+ Add a card","class=l","add card") if r.random()<.5 else ""),"",c,f"width:{r.randint(170,240)}px;min-height:{r.randint(180,380)}px;background:{s.soft};padding:10px;border-radius:{s.rad}px")
        return f'<div class="row" style="gap:12px;align-items:flex-start">{o}</div>'
    def artist(s,t,i):
        p=s.person(); return s.el("span",[f"the artist of {t.lower()}",f"who sings {t.lower()}",f"the artist {p}",p.lower(),f'"{p}"',f"the {ORD[i]} artist",f"to see more songs by {p}",f"to go to the artist {p}"],p,"",p,f"color:{s.mut};width:140px")+s.tx([f"the length of {t.lower()}",f"how long {t.lower()} is"],f"{s.r.randint(2,6)}:{s.r.randint(10,59)}",f"color:{s.mut};width:40px")
    def player(s):
        r=s.r; S=r.sample(SONG,r.randint(4,7)); o="".join(f'<div class="row" style="gap:12px;padding:6px 0">{s.sign("play",t,16)}{s.el("span",[f"the song {t.lower()}",chr(34)+t+chr(34),t.lower(),f"the {ORD[i]} song",f"the title of the {ORD[i]} song"],t,"",t,"width:220px")}{s.artist(t,i)}{s.sign("heart",t,16)}</div>' for i,t in enumerate(S)); s.has|={"play","pause","heart"}
        bar="".join(s.sign(k,size=22) for k in (["shuffle"] if r.random()<.6 else [])+["prev",r.choice(["pause","play"]),"next"]+(["repeat"] if r.random()<.6 else [])); return f'<div>{o}</div><div class="row card" style="justify-content:center;gap:14px;padding:10px;margin-top:12px">{bar}{s.el("input",["the progress bar","the song position slider","the seek bar","to skip ahead in the song","to jump to another part of the song"],"",f"type=range value={r.randint(5,90)}",st="width:220px")}{s.sign("volume",size=18)}{s.el("input",["the volume slider","the volume bar","the sound slider","to make it louder","to make it quieter"],"",f"type=range value={r.randint(5,90)}","volume",st="width:90px")}</div>'
    def mail(s):
        r=s.r; n=r.randint(4,8); P=list(dict.fromkeys(s.person() for _ in range(n))); o=""
        for i,p in enumerate(P): h=s.head(); o+=s.el("div",[f"the email from {p.lower()}",f"the message from {p.lower()}",f"the mail of {p.split()[0].lower()}",f"the {ORD[i]} email",f"the {ORD[i]} message",f"to read the email from {p.lower()}",f"to read what {p.split()[0]} wrote",f"to open the {ORD[i]} email"]+([f"the email about {' '.join(h.lower().split()[-3:])}",f"to read the email about {' '.join(h.lower().split()[-3:])}"] if s.l2 is None else []),f'<b style="width:150px;overflow:hidden;white-space:nowrap">{p}</b><span style="flex:1;overflow:hidden;white-space:nowrap">{H(h)}</span><small>{r.randint(1,12)}:{r.randint(10,59)}</small>',"class=row",p,f"gap:14px;padding:{s.gap+2}px 10px;border-bottom:1px solid {s.line}")
        return f'<div class="row" style="margin-bottom:10px;gap:8px">{s.btn(r.choice(["Compose","New message","New email"]),icon="edit")}{"".join(s.sign(k) for k in r.sample(["archive","trash","refresh","reply","mail","clock"],3))}</div><div class="card">{o}</div>'
    def chat(s):
        r=s.r; s.has|={"send","clip"}; m="".join(f'<div style="display:flex;justify-content:{"flex-end" if i%2 else "flex-start"};margin:8px 0"><div style="background:{s.c1 if i%2 else s.soft};color:{"#fff" if i%2 else "inherit"};padding:8px 12px;border-radius:12px;max-width:60%">{s.words(4,16)}</div></div>' for i in range(r.randint(3,6))); n=["the message box","the message field","the box to type a message","the chat box","the message input","where you type a message","the text field for a message","to type a message","to write a reply","to write something back"]
        return f'<div class="card" style="padding:12px;width:{r.randint(420,760)}px">{m}<div class="row" style="gap:8px;margin-top:10px">{s.sign("clip")}{s.el("input",n,"",f"class=i placeholder={chr(34)}{r.choice(["Type a message","Write a message...","Message","Aa","Reply...",""])}{chr(34)}","message",f"flex:1;height:{s.h}px")}{s.sign("mic") if r.random()<.4 else ""}{s.sign("send") if r.random()<.6 else s.btn("Send",extra=["the send button"])}</div></div>'
    def text(s):
        h=s.r.choice(SECT+HEAD) if s.l2 is None or s.r.random()<.2 else s.head(); return s.el("h2",[f'"{h}"',f'the heading "{h}"',f"the {h.lower()} section",f"the {h.lower()} heading"],H(h),"",h,"width:fit-content")+f'<p style="max-width:720px">{s.words(20,60)}</p>'+(f'<div class="row" style="gap:10px;margin:10px 0">{"".join(s.btn(x,c) for x,c in zip(s.r.sample(ACT,2),["b","b2"]))}</div>' if s.r.random()<.5 else "")
    def title(s): h=s.head(); return s.el("h1",["the title","the page title","the big title",f'the title "{h}"',f"the text '{h}'",f'"{h}"'],H(h),"",h,"width:fit-content;max-width:90%;margin:8px "+s.r.choice(["auto","0"]))
    def switches(s): return "".join(s.toggle(x,s.r.choice([None,520])) for x in s.r.sample(TOG,s.r.randint(3,7)))+(s.slider(s.r.choice(["Volume","Brightness","Text size"])) if s.r.random()<.4 else "")
    def filters(s): return f'<div class="card" style="padding:12px;width:220px"><b>Filters</b>{"".join(s.check(x) for x in s.r.sample(CHK[-7:]+THING[:6],4))}{s.slider("Price") if s.r.random()<.5 else ""}</div>'
    # whole screens
    def style(s):
        r=s.r; dark=r.random()<.27; hue=r.randint(0,359); s.c1=f"hsl({hue},{r.randint(45,90)}%,{r.randint(32,52)}%)"; s.c2=f"hsl({(hue+r.randint(30,200))%360},60%,50%)"; bg="#fff" if r.random()<.5 else f"hsl({hue},{r.randint(0,30)}%,{r.randint(94,99)}%)"; fg="#222"; s.line="#ddd"; s.mut="#777"; s.soft=f"hsl({hue},20%,93%)"; card="#fff"
        if dark: bg=f"hsl({hue},{r.randint(0,25)}%,{r.randint(6,14)}%)"; fg="#eee"; s.line="#444"; s.mut="#999"; s.soft=f"hsl({hue},12%,20%)"; card=f"hsl({hue},10%,16%)"
        s.bg,s.fg,s.card,s.dark=bg,fg,card,dark; s.rad=r.choice([0,2,4,6,8,12,20]); s.h=r.choice([24,28,32,36,40,44,48]); s.isz=r.choice([16,18,20,22,24]); s.gap=r.choice([4,6,8,12]); s.fw=r.randint(160,380); s.cb=r.choice([13,14,16,18,20]); s.tg=r.choice([18,20,22,24,28]); s.la=r.choice(["left","right"]); fs=r.choice([12,13,14,14,15,16,17]); font=r.choice(FONTS); bd=r.choice([f"1px solid {s.line}",f"1px solid {s.mut}",f"2px solid {s.line}","none"]); ib=s.soft if bd=="none" else card; under=r.random()<.12; up=r.random()<.12
        s.css=f"""*{{box-sizing:border-box}}body{{margin:0;background:{bg};color:{fg};font:{fs}px '{font}',sans-serif;overflow:hidden}}h1,h2,h3{{margin:8px 0}}small{{color:{s.mut}}}.row{{display:flex;align-items:center;gap:12px}}.card{{background:{card};border:1px solid {s.line};border-radius:{s.rad}px;{'box-shadow:0 2px 8px #0002;' if r.random()<.4 else ''}}}
.i{{background:{ib};color:{fg};border:{bd};border-radius:{min(s.rad,14)}px;padding:0 10px;font:inherit;{f'border:0;border-bottom:2px solid {s.mut};border-radius:0;background:transparent;' if under else ''}}}textarea.i{{padding:8px 10px}}.b,.b2{{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:{s.h}px;padding:0 {r.choice([8,12,16,22])}px;border-radius:{s.rad}px;font:inherit;border:1px solid {s.c1};white-space:nowrap;{'text-transform:uppercase;' if up else ''}}}
.b{{background:{s.c1};color:#fff}}.b2{{background:transparent;color:{r.choice([fg,s.c1])};border-color:{r.choice([s.line,s.mut,s.c1])}}}.l{{color:{s.c1};background:none;border:0;font:inherit;padding:0;{'text-decoration:underline' if r.random()<.5 else ''}}}.t{{font-weight:600}}.ib{{background:none;border:0;color:inherit;padding:{r.choice([2,4,6,8])}px;position:relative;font:inherit;line-height:0;border-radius:{s.rad}px;{f'border:1px solid {s.line};' if r.random()<.2 else ''}}}.bdg{{position:absolute;right:-3px;top:-3px;background:#e33;color:#fff;font:bold 10px/14px sans-serif;min-width:14px;border-radius:8px;text-align:center}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:{s.gap+1}px 10px;text-align:left;border-bottom:1px solid {s.line};font-weight:normal}}th{{font-weight:600}}a{{color:inherit;text-decoration:none}}"""
    def header(s):
        r=s.r; n=r.choice(["Northwind","Acme","Lumen","Brightside","Papaya","Atlas","Kiwi & Co","Orbit","Fernhill","Nimbus"]); logo=s.el("a",["the logo",f"the {n.lower()} logo",f'"{n}"',"to go to the home page","to go to the homepage","to return to the start page","to go back to the main page"],(s.svg(r.choice(["globe","star","home","heart","moon"]),26,f"color:{s.c1}") if r.random()<.6 else "")+f"<b>{n}</b>","class=row",n,"gap:6px;font-size:20px"); nav="".join(s.el("a",s.lab(x,"link","tab","menu item")+go(x),x,"",x,"padding:4px 0;white-space:nowrap") for x in r.sample(NAV,r.randint(0,6))); ic="".join(s.sign(k,badge=k in("cart","bell") and r.random()<.5,top=True) for k in r.sample(["cart","user","bell","heart","globe","help","settings","moon"],r.randint(0,4))); lg="".join(s.btn(x,c) for x,c in zip(r.choice([["Log in","Sign up"],["Sign in"],["Get started"],["Book now"]]),["b2","b"])) if r.random()<.45 else ""
        P=[(s.sign("menu") if r.random()<.3 else "")+logo,f'<div class="row" style="gap:{r.randint(12,28)}px">{nav}</div>',s.search() if r.random()<.65 else "",f'<div class="row" style="gap:{r.randint(4,16)}px">{ic}{lg}</div>']
        if r.random()<.3: P[1],P[2]=P[2],P[1]
        col=r.random()<.18; return f'<div class="row" style="padding:{r.choice([8,12,18])}px {r.choice([16,32,60])}px;justify-content:space-between;border-bottom:1px solid {s.line};{f"background:{s.c1};color:#fff" if col else f"background:{s.card}"}"><div class="row">{P[0]}</div>{P[1]}{P[2]}{P[3]}</div>'
    def footer(s):
        r=s.r; b=r.sample(list(BRAND),r.randint(3,5)); return f'<div class="row" style="position:absolute;left:0;right:0;bottom:0;background:{s.soft};padding:12px 40px;justify-content:space-between"><div class="row">{"".join(s.el("a",s.lab(x,"link")+GO.get(x,[]),x,"",x) for x in r.sample(["Terms","Privacy policy","Cookies","Imprint","Accessibility","Sitemap","Help center"],3))}</div><div class="row">{"".join(s.el("a",[f"the {BRAND[x].split()[-1]} icon",f"the {BRAND[x]} link",f"the {BRAND[x]} logo",BRAND[x].split()[-1],f"to follow them on {BRAND[x].split()[-1]}",f"to go to their {BRAND[x].split()[-1]} page"],s.I.svg("simple-icons",[x],20,"fill:currentColor") or x,"",BRAND[x],"display:block") for x in b)}</div></div>'
    def popup(s):
        r=s.r; t,a=r.choice(ASK).split("|"); w=r.randint(300,520); x=s.el("button",["the x","the close button","the close button of the popup","the close icon","the x in the dialog","the cross to close the dialog","to close the popup","to close the dialog","to get rid of the popup"],s.svg("close",18),'class="ib"',"close","position:absolute;right:10px;top:10px") if r.random()<.7 else ""; ex=s.field(r.choice(["email","name","title"]),"top") if r.random()<.2 else ""; s.has.add("close")
        b="".join(s.btn(y,"b" if i==0 else "b2",extra=[f"the {y.lower()} button in the popup",f"the {y.lower()} button in the dialog"]) for i,y in enumerate(a.split(","))); return f'<div style="position:fixed;inset:0;background:rgba(0,0,0,{r.choice([.3,.5,.6,0])})"></div><div class="card" style="position:fixed;left:{r.randint(30,70)}%;top:{r.randint(35,60)}%;transform:translate(-50%,-50%);width:{w}px;padding:22px;box-shadow:0 10px 40px #0006">{x}<h3 style="margin-right:30px">{t}</h3><p>{s.words(8,20)}</p>{ex}<div class="row" style="justify-content:{r.choice(["flex-end","flex-start","center"])};gap:10px">{b}</div></div>'
    def cookies(s):
        r=s.r; a=r.choice([["Accept all","Reject all","Cookie settings"],["Accept","Decline"],["Allow all cookies","Manage preferences"],["OK"],["Got it"],["Alle cookies accepteren","Weigeren"],["Alle akzeptieren","Ablehnen","Einstellungen"]]); b="".join(s.btn(y,"b" if i==0 else r.choice(["b2","l"]),extra=["to accept the cookies","the button to accept cookies"] if i==0 else ["to refuse the cookies","the button to reject cookies"] if y in("Reject all","Decline","Weigeren","Ablehnen") else []) for i,y in enumerate(a)); s.has.add("cookie"); return f'<div class="card row" style="position:fixed;{r.choice(["left:0;right:0;bottom:0","left:20px;bottom:20px;width:420px;flex-wrap:wrap","right:20px;bottom:20px;width:460px;flex-wrap:wrap","left:0;right:0;top:0"])};padding:16px 24px;box-shadow:0 0 20px #0004;gap:12px"><span style="flex:1;min-width:200px">We use cookies to improve your experience.</span>{b}</div>'
    def web(s):
        r=s.r; C=[s.form,s.table,s.cards,s.results,s.tabs,s.fold,s.text,s.text,s.switches,s.month,s.chat,s.cards]; k=r.sample(C,r.randint(2,4)); hero=f'<div style="padding:{r.randint(20,60)}px 0;text-align:{r.choice(["left","center"])}">{s.title()}<div style="display:flex;justify-content:center;margin:16px 0">{s.search(True)}</div></div>' if r.random()<.3 else ""; b="".join(f'<div style="margin:14px 0">{f()}</div>' for f in k)
        if r.random()<.3: b=f'<div class="row" style="align-items:flex-start;gap:24px"><div>{b}</div><div>{r.choice([s.form,s.filters,s.text])()}</div></div>'
        crumb=""
        if r.random()<.2: x=r.sample(NAV,3); crumb='<div class="row" style="gap:8px;margin:8px 0">'+" / ".join(s.el("a",s.lab(y,"breadcrumb",bare=False),y,"class=l",y) for y in x)+"</div>"
        return s.header()+f'<div style="padding:10px {r.choice([16,40,80,140])}px">{crumb}{hero}{b}</div>'+(s.footer() if r.random()<.4 else "")+(s.popup() if r.random()<.14 else s.cookies() if r.random()<.14 else "")
    def app(s,win=False):
        r=s.r; it=r.sample(SIDE,r.randint(5,11)); w=r.randint(170,260); sel=r.randint(0,4); ic=["home","mail","folder","calendar","user","settings","star","clock","image","lock","globe","file"]; side="".join(s.el("div",s.lab(x,"tab","menu item","item in the sidebar","page")+go(x),(s.svg(r.choice(ic),18) if s.gap!=6 else "")+f"<span>{x}</span>","class=row",x,f"padding:{s.gap+2}px 12px;gap:10px;border-radius:{s.rad}px;{f'background:{s.c1};color:#fff' if i==sel else ''}") for i,x in enumerate(it))
        C=r.sample([s.table,s.files,s.board,s.player,s.mail,s.chat,s.switches,s.form,s.month,s.tools,s.tabs],r.randint(1,3)); top=f'<div class="row" style="justify-content:space-between;margin-bottom:12px"><h2>{it[sel]}</h2>{s.search() if r.random()<.6 else ""}<div class="row">{"".join(s.sign(k) for k in r.sample(["plus","filter","sort","grid","download","help","bell","user"],r.randint(0,4)))}{s.btn(r.choice(ACT)) if r.random()<.5 else ""}</div></div>'; sh=f'<div style="margin-bottom:10px">{s.search()}</div>' if "sf" not in s.has and r.random()<.3 else ""
        return f'<div style="display:flex;height:{"100%" if win else "100vh"}"><div style="width:{w}px;flex:none;background:{s.soft};padding:10px;overflow:hidden">{sh}{side}</div><div style="flex:1;padding:16px;overflow:hidden">{top}{"".join(f"<div style=margin-bottom:14px>{f()}</div>" for f in C)}</div></div>'+(s.popup() if not win and r.random()<.15 else "")
    def desktop(s):
        """a desktop with icons, a window and a task bar"""
        r=s.r; A=r.sample(list(APPS),r.randint(6,14)); ico=lambda x,z: s.I.svg("logos",[x+"-icon",x],z) or s.I.svg("simple-icons",[APPS[x].replace(" ","")],z,"fill:currentColor"); A=[x for x in A if ico(x,20)]; A=list({APPS[x]:x for x in A}.values()); k=r.randint(0,len(A)//2); z=r.randint(34,52); o=""
        D=[("Recycle Bin",["the recycle bin","the trash","the bin","the recycle bin icon"],s.svg("trash",z,"color:#dfe8f0"))]+[(APPS[x].title(),[f"the {APPS[x]} icon",f"{APPS[x]}",f"the {APPS[x]} shortcut",f'the "{APPS[x].title()}" icon'],ico(x,z)) for x in A[:k]]+[(x,[f"the {x.lower()} folder",f"the {x.lower()} icon",f'"{x}"'],s.svg("folder",z,"color:#f0c050")) for x in r.sample(DIR,r.randint(0,3))]+[(x,[f"the {x.lower()} file",x.lower(),f'"{x}"'],s.svg("file",z,"color:#eee")) for x in r.sample(DOC,r.randint(0,3))]; s.has|={"trash"}
        for i,(n,p,v) in enumerate(D): o+=s.el("div",p,f'<div style="display:flex;justify-content:center">{v}</div>{H(n)}',"",n,f"position:absolute;left:{12+i//7*96}px;top:{12+i%7*92}px;width:88px;text-align:center;color:#fff;text-shadow:0 1px 3px #000;font:12px Open Sans;padding:4px")
        n=r.choice(["Settings","File Explorer","Music","Mail","Notes","Control Panel","Project board","Contacts"]); cp=[("the minimize button","to minimize the window"),("the maximize button","to maximize the window"),("the close button of the window","the x of the window","to close the window","the close button")]; g=[("−","□","✕"),("–","▢","×")][r.randint(0,1)]; s.has|={"close"}
        bar=f'<div class="row" style="height:32px;background:{s.soft};justify-content:space-between;gap:0"><span style="padding:0 12px">{n}</span><div style="display:flex">{"".join(s.el("div",list(q),x,"","close" if j==2 else "",f"width:44px;height:32px;display:flex;align-items:center;justify-content:center") for j,(q,x) in enumerate(zip(cp,g)))}</div></div>'; w=f'<div style="position:absolute;left:{r.randint(8,28)}%;top:{r.randint(2,12)}%;width:{r.randint(55,70)}%;height:{r.randint(65,82)}%;background:{s.bg};box-shadow:0 8px 40px #0008;border-radius:{r.choice([0,8])}px;overflow:hidden">{bar}<div style="height:calc(100% - 32px)">{s.app(True)}</div></div>' if r.random()<(.4 if FRAME else .8) else ""
        if FRAME and not w and r.random()<.9: big=r.random()<.65; w=f'<div style="position:absolute;{"left:0;top:0;width:100%;height:calc(100% - 46px)" if big else f"left:{r.randint(5,25)}%;top:{r.randint(1,10)}%;width:{r.randint(60,74)}%;height:{r.randint(70,84)}%;box-shadow:0 8px 40px #0008"};background:{s.bg};overflow:hidden">{s.frame(s.web() if r.random()<.75 else s.app(True))}</div>'
        tz=r.choice([20,24,28]); T="".join(s.el("div",[f"the {APPS[x]} icon in the taskbar",f"{APPS[x]} in the taskbar"]+([f"the {APPS[x]} icon",f"{APPS[x]}"] if x not in A[:k] else []),ico(x,tz),"",APPS[x],"padding:6px") for x in A[k:]+A[:k][:2]); st=s.el("div",["the start button","the start menu","the windows button","the windows icon"],s.I.svg("mdi",["microsoft-windows"],tz,"color:#3aa0f0"),"","start","padding:6px"); tr=s.el("div",["the clock","the time","the date and time"],f"{r.randint(0,23):02d}:{r.randint(0,59):02d}<br>{r.randint(1,28)}/{r.randint(1,12)}/2026","","clock","font:11px Open Sans;text-align:right;padding:4px 10px"); s.has|={"clock","wifi","volume"}; sf=s.el("div",["the search field in the taskbar","the search box in the taskbar","the taskbar search"],s.svg("search",14)+"<span>Search</span>","class=row","search",f"background:{s.card};border-radius:16px;padding:4px 14px;gap:8px;width:{r.randint(140,240)}px") if r.random()<.5 else ""
        tb=f'<div class="row" style="position:absolute;left:0;right:0;bottom:0;height:46px;background:{s.card};justify-content:{r.choice(["center","flex-start"])};gap:4px">{st}{sf}{T}<div class="row" style="position:absolute;right:0;gap:6px;background:{s.card}">{s.sign("wifi",size=16)}{s.sign("volume",size=16)}{tr}</div></div>'
        return f'<div style="position:relative;width:100vw;height:100vh;overflow:hidden">{s.pic("position:absolute;inset:0") if r.random()<.6 else f"<div style={chr(34)}position:absolute;inset:0;background:linear-gradient({r.randint(0,360)}deg,{s.c1},{s.c2}){chr(34)}></div>"}{o}{w}{tb}</div>'+(s.popup() if r.random()<.15 else "")
    def frame(s,body,wctl=True):
        """a browser around a page: tabs, arrows, address bar, menus"""
        r=s.r; keep=(s.isz,s.pack); s.pack=r.choice(["mdi","ic","fluent","tabler","lucide","bi"]); s.isz=r.choice([16,16,18,20]); dark=s.dark if r.random()<.6 else r.random()<.5; bar=r.choice(["#202124","#1c1b22","#2b2b2b","#35363a","#111"]) if dark else r.choice(["#fff","#f1f3f4","#f9f9fb","#e8eaed","#f7f7f7"]); strip=r.choice(["#35363a","#000","#1c1b22","#3b3b3b"]) if dark else r.choice(["#dee1e6","#f0f0f4","#cfd8e3","#e8e8e8"]); fg="#ddd" if dark else "#444"; f=r.choice([11,12,13]); th=r.choice([30,34,38,40]); bh=r.choice([32,36,40,44]); s.has|={"back","refresh","star","plus","close","home","next"}
        def ic(k,p,extra=""): return s.el("button",p,s.svg(k),"class=ib",st=f"color:{fg};padding:6px;border:0;{extra}")
        T=[]
        for i in range(r.randint(1,7)):
            t=r.choice([s.head(),r.choice(NAV)+" - "+r.choice(["Northwind","Acme","YouTube","Wikipedia","GitHub","Gmail"]),r.choice(["New Tab","Google","YouTube","Inbox (12)","Google Docs","Reddit","Amazon","Netflix","ChatGPT","Spotify","Google Maps","Calendar"]),r.choice(DOC)]); T.append(t)
        T=list(dict.fromkeys(T)); on=r.randrange(len(T)); w=min(240,(900 if wctl else 600)//len(T)); tabs=""
        for i,t in enumerate(T):
            l=t.lower(); sh=t.split(" - ")[0]; x=s.el("span",[f"the x on the {sh.lower()} tab",f"the close button of the {sh.lower()} tab",f'to close the "{sh}" tab']+(["the x on the tab","the close tab button","the close button of the tab"] if len(T)==1 else []),s.svg("close",12),"","","padding:3px;line-height:0") if r.random()<.8 else ""
            tabs+=s.el("div",[f'the "{t}" tab',f"the {sh.lower()} tab",f"the {ORD[i]} tab",f'the "{sh}" tab']+(["the last tab"] if i==len(T)-1 and i else [])+(["the current tab","the open tab"] if i==on else []),f'<span style="width:14px;height:14px;border-radius:3px;flex:none;background:hsl({r.randint(0,359)},70%,50%)"></span><span style="flex:1;overflow:hidden;white-space:nowrap">{H(t)}</span>{x}',"class=row",t,f"width:{w}px;height:{th-6}px;gap:8px;padding:0 8px;border-radius:8px 8px 0 0;overflow:hidden;{f'background:{bar}' if i==on else ''}")
        cp=[(["the minimize button","to minimize the window",'the "Minimize" button'],"−"),(["the maximize button","to maximize the window",'the "Maximize" button'],"□"),(["the close button of the window","the x of the window","to close the window","the close button of the browser","the x in the top right corner"],"✕")]
        ctl="".join(s.el("div",q,x,"","",f"width:44px;height:{th}px;display:flex;align-items:center;justify-content:center;color:{fg}") for q,x in cp) if wctl else ""
        exp=s.el("button",["the button to search the tabs","the tab search button",'the "Search tabs" button','the "Expand tabs" button',"the arrow to show all tabs"],r.choice(["⌄","▾"]),"class=ib",st=f"color:{fg};padding:8px;border:0") if r.random()<.4 else ""
        top=f'<div class="row" style="background:{strip};height:{th}px;gap:2px;padding-left:6px;align-items:flex-end;color:{fg}">{exp if r.random()<.5 else ""}{tabs}{ic("plus",["the new tab button","the plus to open a new tab","to open a new tab",chr(34)+"New tab"+chr(34),"the plus next to the tabs"])}<div style="margin-left:auto;display:flex">{ctl}</div></div>'
        n=r.choice(["northwind.com","en.wikipedia.org/wiki/Bicycle","www.youtube.com","mail.google.com/mail/u/0","github.com/acme/app","www.acme.org/shop","localhost:3000","docs.google.com/document/d/1a2b","news.ycombinator.com",""]); star=s.el("span",["the bookmark star","the star in the address bar","to bookmark this page","the bookmark button of the browser",'the "Bookmark this tab" button'],s.svg("star",16),"","","line-height:0;padding:4px") if r.random()<.75 else ""; lock=s.el("span",["the lock in the address bar","the site information icon",'the "View site information" button',"the padlock"],s.svg(r.choice(["lock","info"]),14),"","","line-height:0;padding:4px") if r.random()<.75 else ""; s.has|={"lock","info"}
        url=f'<div class="row" style="flex:1;max-width:{r.choice([2000,2000,700,900])}px;margin:0 {r.choice(["auto","6px"])};height:{bh-8}px;gap:6px;padding:0 10px;border-radius:{r.choice([4,8,20])}px;background:{strip if r.random()<.7 else s.bg}">{lock}{s.el("div",["the address bar","the url bar","the url field","the web address",chr(116)+"he "+chr(34)+"Address and search bar"+chr(34)+" field","the address field of the browser","the location bar"],n or r.choice(["Search Google or type a URL","Search or enter address"]),"","address",f"flex:1;color:{fg};overflow:hidden;white-space:nowrap;line-height:{bh-10}px")}{star}</div>'
        more=s.el("button",["the browser menu","the menu of the browser","the three dots in the top right corner",'the "Customize and control" button',"the browser settings menu"],s.svg(r.choice(["dots","dots","menu","dots2"])),"class=ib",st=f"color:{fg};padding:6px;border:0"); s.has|={"dots","dots2","menu"}
        ex=ic("settings",["the extensions button","the puzzle piece","the extensions icon",'the "Extensions" button']).replace(s.svg("settings"),s.I.svg("mdi",["puzzle-outline"],s.isz)) if r.random()<.6 else ""; av=s.el("div",["the profile picture","the profile button of the browser","the round profile picture"],r.choice("ABDEJKMNPRS"),"","",f"width:{s.isz+6}px;height:{s.isz+6}px;border-radius:50%;background:hsl({r.randint(0,359)},50%,45%);color:#fff;display:flex;align-items:center;justify-content:center;font-size:12px") if r.random()<.6 else ""; dl=ic("download",["the downloads button","the downloads icon","the download arrow in the toolbar"]) if r.random()<.3 else ""
        s.has|={"user","settings","download"}
        mid=f'<div class="row" style="background:{bar};height:{bh}px;gap:{r.choice([0,2,4])}px;padding:0 8px;color:{fg}">{ic("back",["the back button","the back arrow","to go back",chr(116)+"he "+chr(34)+"Back"+chr(34)+" button","the arrow to go back","the back button of the browser"])}{s.el("button",["the forward button","the forward arrow","to go forward",chr(116)+"he "+chr(34)+"Forward"+chr(34)+" button"],s.I.svg(s.pack,["arrow-right","arrow-forward"],s.isz) or "→","class=ib",st=f"color:{fg};padding:6px;border:0;opacity:{r.choice([1,.5])}")}{ic("refresh",["the reload button","the refresh button","to reload the page","the refresh icon",chr(116)+"he "+chr(34)+"Reload"+chr(34)+" button","the round arrow"])}{ic("home",["the home button of the browser","the browser home button"]) if r.random()<.3 else ""}{url}{dl}{ex}{av}{more}</div>'
        bm=f'<div class="row" style="background:{bar};height:28px;gap:4px;padding:0 10px;color:{fg}">'+"".join(s.el("div",[f"the {b.lower()} bookmark",f'the "{b}" bookmark'],f'<span style="width:12px;height:12px;border-radius:3px;background:hsl({r.randint(0,359)},70%,50%)"></span>{b}',"class=row",b,"gap:6px;padding:3px 8px") for b in r.sample(["Gmail","YouTube","News","Maps","Bank","School","Recipes","Work","Reddit","Twitch","Translate","Weather","Netflix"],r.randint(3,8)))+"</div>" if r.random()<.4 else ""
        s.isz,s.pack=keep; return f'<div style="display:flex;flex-direction:column;height:100%"><div style="font:{f}px Roboto,Open Sans;border-bottom:1px solid {s.line};flex:none">{top}{mid}{bm}</div><div style="position:relative;flex:1;overflow:hidden;transform:translateZ(0);background:{s.bg}">{body}</div></div>'
    def browser(s): return f'<div style="height:100vh">{s.frame(s.web() if s.r.random()<.75 else s.app(True))}</div>'
    def make(s):
        s.style()
        if GOAL: u=s.r.random(); w=s.site if u<.72 else s.web if u<.86 else lambda:s.app(True); b=f'<div style="height:100vh">{s.frame(w())}</div>' if s.r.random()<.35 else f'<div style="height:100vh;position:relative;overflow:hidden">{w()}</div>'; s.missing()
        else: b=s.screen()
        return f"<!doctype html><meta charset=utf8><style>{s.css}</style><body>{b}"
    def screen(s): return s.r.choice([s.web]*(2 if FRAME else 5)+[s.app]*(1 if FRAME else 4)+[s.desktop]*(5 if FRAME else 3)+[s.browser]*(5 if FRAME else 0))()
JS="""()=>[...document.querySelectorAll('[data-i]')].map(e=>{const b=e.getBoundingClientRect(),W=innerWidth,H=innerHeight,x0=Math.max(b.left,0),y0=Math.max(b.top,0),x1=Math.min(b.right,W),y1=Math.min(b.bottom,H);if(x1-x0<4||y1-y0<4||(x1-x0)*(y1-y0)<.75*b.width*b.height)return null;let n=0,c=0,k=0;for(const u of [.5,.2,.8])for(const v of [.5,.2,.8]){const q=document.elementFromPoint(x0+u*(x1-x0),y0+v*(y1-y0));const h=q&&(q===e||e.contains(q))?1:0;if(!k)c=h;k++;n+=h}const s=getComputedStyle(e);return c&&n>6?[+e.dataset.i,x0,y0,x1,y1,s.backgroundColor,s.color,e.className,s.borderTopWidth]:null}).filter(x=>x)"""
def where(b,W,H):
    """words for a place on the screen"""
    x,y=(b[0]+b[2])/2/W,(b[1]+b[3])/2/H; v="top" if y<.2 else "bottom" if y>.8 else ""; h="left" if x<.25 else "right" if x>.75 else ""
    return [f"in the {v} {h} corner",f"at the {v} {h}",f"in the {v} {h}"] if v and h else [f"at the {v}",f"at the {v} of the screen"] if v else [f"on the {h}",f"on the {h} side"] if h else ["in the middle"] if .35<x<.65 and .35<y<.65 else []
def tint(c):
    v=[float(x) for x in re.findall(r"[\d.]+",c)]
    if len(v)>3 and v[3]<.5: return ""
    h,l,s=colorsys.rgb_to_hls(*[x/255 for x in v[:3]]); h*=360
    if l<.12: return "black"
    if l>.93: return "white"
    if s<.13: return "light gray" if l>.72 else "dark gray" if l<.35 else "gray"
    n="red" if h<14 or h>345 else "orange" if h<42 else "yellow" if h<66 else "green" if h<160 else "teal" if h<190 else "blue" if h<250 else "purple" if h<292 else "pink"
    if n=="orange" and l<.35: return "brown"
    return ("light " if l>.75 else "dark " if l<.24 else "")+n
def paint(e,bg,fg,cl,bw,r):
    """what something looks like"""
    b,f,t=tint(bg),tint(fg),e["t"]; q=r.choice(["'",'"']); c=cl.split(); k=e["p"]
    if c and c[0] in("b","b2") and t:
        if b: return [f"the {b} button",f"the {b} {t.lower()} button",f"a {b} button with the text {q}{t}{q}",f"a {b} rectangular button with {f} text {q}{t}{q}",f"the {b} button with {f} text"]
        return [f"a button with {f} text {q}{t}{q}",f"a button with the text {q}{t}{q}",f"the {f} {t.lower()} button"]
    if c and c[0]=="l" and t: return [f"a {f} text link with the text {q}{t}{q}",f"a link with the text {q}{t}{q}",f"a {f} link labeled {q}{t}{q}"]
    if c and c[0]=="ib": i=[x[4:] for x in k if x.endswith(" icon") and x.startswith("the ")]; return [f"a {f} {i[0]}",f"the {f} {i[0]}"]+([f"a {f} {i[0]} on a {b} background"] if b else []) if i else []
    if t and any(x.endswith((" link"," tab")) for x in k): return [f"a {f} text link with the text {q}{t}{q}",f"the text {q}{t}{q}"]+([f"a {b} tab with {f} text {q}{t}{q}"] if b else [])
    return []
def words(E,no,has,r,W,H):
    """only names that fit one thing on the screen; things with the same name get a place or a number"""
    G=collections.defaultdict(list)
    for k,(e,b) in enumerate(E):
        for p in {p.lower():p for p in r.sample(e["p"],len(e["p"]))}.values(): G[p.lower()].append((k,p))  # one spelling of each name
    O=[dict(b=[round(b[0]/W,5),round(b[1]/H,5),round(b[2]/W,5),round(b[3]/H,5)],t=e["t"],p=[],**({"z":1} if e.get("z") else {})) for e,b in E]; inside=lambda a,b: a[0]<=b[0]+1 and a[1]<=b[1]+1 and a[2]>=b[2]-1 and a[3]>=b[3]-1
    for p,v in G.items():
        if len(v)==1:
            k,q=v[0]; O[k]["p"].append(q); w=where(E[k][1],W,H)
            if w and q.startswith("the ") and not re.search(r" (for|in|of|next to|on) ",q) and r.random()<.12: O[k]["p"].append(q+" "+r.choice(w))
            continue
        if not p.startswith("the ") or re.match("the (first|second|third|fourth|fifth|sixth|last|top) ",p) or len(v)>10: continue
        B=[E[k][1] for k,_ in v]; mid=[((b[0]+b[2])/2,(b[1]+b[3])/2) for b in B]; P=[set(where(b,W,H)) for b in B]
        for i,(k,q) in enumerate(v):
            u=[w for w in sorted(P[i]) if not any(w in x for j,x in enumerate(P) if j!=i)]
            if u and r.random()<.5: O[k]["p"].append(q+" "+r.choice(u))
        ys=[m[1] for m in mid]; xs=[m[0] for m in mid]; col=max(xs)-min(xs)<W*.04; row=max(ys)-min(ys)<H*.02
        if (col or row) and len(v)>1:
            o=sorted(range(len(v)),key=lambda i:mid[i][1 if col else 0])
            for n,i in enumerate(o):
                k,q=v[i]; c=[f"the {ORD[n]} {q[4:]}"] if n<10 else []
                if n==len(o)-1: c.append(f"the last {q[4:]}")
                if len(v)==2: c.append(f"the {(('top','bottom') if col else ('left','right'))[n]} {q[4:]}")
                O[k]["p"].append(r.choice(c))
    pres={p for p in G}; tx=[e["t"].lower() for e,_ in E if len(e["t"])>2]; N=[]
    c=[f"the {F[k][1].split(',')[0]} {'dropdown' if F[k][2]=='select' else r.choice(['field','box','input'])}" for k in r.sample(list(F),6) if "f:"+k not in has and k not in("to","from","title","name")]+[r.choice(SIGN[k][1]) for k in r.sample(list(SIGN),6) if k not in has and k not in("dots2","folder","file","info","text","image")]+[f'the "{x}" button' for x in r.sample(ACT,5)]+[r.choice([f'the "{x}" link',f"the {x.lower()} link",f"the {x.lower()} tab",f'the "{x}" menu item']) for x in r.sample(NAV+SIDE,3)]+[f"{r.choice(FN)} {r.choice(LN)}"]+[f'"{x}"' for x in r.sample(HEAD+THING+SIDE,2)]+[f"the {r.choice(['dark mode','bluetooth','night light'])} switch",f"the email from {r.choice(FN).lower()} {r.choice(LN).lower()}"]
    if "sf" not in has: c+=["the search field","the search bar","the search box"]
    for x in no+c:  # what this page itself says is missing comes first
        l=x.lower(); k=re.sub(r'^the |"| (button|field|box|input|dropdown|switch|icon|link)$',"",l)
        if l in pres or any(k in t or t in k for t in tx) or any(k in p for p in pres): continue
        N.append(x)
    return [o for o in O if o["p"]],N
def run(a):
    """one shard in one process"""
    out,n,seed=a; import io; from PIL import Image; from playwright.sync_api import sync_playwright; r=random.Random(seed); I=Set(); New=Page; M=[]; pos=0; tmp=tempfile.mkdtemp()+"/p.html"; bad=0
    with sync_playwright() as pw,open(out+".bin","wb") as f:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROME") or None,args=["--no-sandbox","--disable-gpu","--allow-file-access-from-files","--disable-dev-shm-usage"])
        if DESK: import shell; shell.load(I,ICONS+"/ic2"); New=shell.Desk
        if CAL: import cal; New=cal.Cal
        while len(M)<n:
            W,H=r.choice(SIZES+[(1920,1088)]*8 if DESK else SIZES); z=r.choice([1,1,1,1.25,1.5]) if W>1400 else r.choice([1,1,1,1.25]); p=New(r,I); s=p.make(); open(tmp,"w",encoding="utf8").write(s); w,h=round(W/z),round(H/z); c=b.new_context(viewport=dict(width=w,height=h),device_scale_factor=z); g=c.new_page()
            try: g.goto(("file:///"+tmp.replace("\\","/")) if os.name=="nt" else "file://"+tmp,wait_until="load",timeout=15000); R=g.evaluate(JS); s=g.screenshot(type="png")
            except Exception as e: bad+=1; print("skip",repr(e)[:100],flush=True); c.close(); continue
            c.close(); E,N=words([(dict(p.e[i],p=p.e[i]["p"]+paint(p.e[i],*c,r)),(x0,y0,x1,y1)) for i,x0,y0,x1,y1,*c in R],p.no,p.has,r,w,h)
            if DESK: E=[e for e in E if e.pop("z",0) or r.random()<.5]  # most questions about the desktop itself
            if len(E)<4: continue
            for e in E:
                r.shuffle(e["p"])
                if GOAL or CAL: e["p"].sort(key=lambda p:not p.startswith("to ")); g=sum(p.startswith("to ") for p in e["p"]); e["p"]=e["p"][:min(g,7)]+e["p"][g:g+(5 if g else 12)]
                else: e["p"]=e["p"][:12]
            im=Image.open(io.BytesIO(s)).convert("RGB"); q=io.BytesIO(); im.save(q,"JPEG",quality=r.choice([88,92,95]),subsampling=0); q=q.getvalue(); f.write(q); M.append(dict(W=im.width,H=im.height,E=E,no=N[:16],fix=1,src="pages",id=f"{seed}.{len(M)}",o=pos,n=len(q))); pos+=len(q)
        b.close()
    json.dump(M,open(out+".tmp","w")); os.rename(out+".tmp",out+".json"); return f"{out} {len(M)} screens {sum(len(m['E']) for m in M)} things {pos/1e6:.0f} MB {bad} skipped"
if __name__=="__main__":
    from concurrent.futures import ProcessPoolExecutor
    out,n,sh=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); seed=int(sys.argv[4]) if len(sys.argv)>4 else 0
    with ProcessPoolExecutor(int(os.environ.get("PROCS","12"))) as P:
        for x in P.map(run,[(f"{out}{i:03d}",sh,seed*1000+i) for i in range(n//sh)]): print(x,flush=True)
