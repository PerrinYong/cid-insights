import translations from './reports.json'
import type { MacroReport } from '@/types/serving'

// Translations belong to the public edition. Never apply old copy after the source changes.
const introductions: Record<string, [number, string]> = {
  'project-9a6f92e468e1a10a4a42': [4066668360, 'In Inkstage, readers press 1 or 2 to explore twelve endings across three Chinese short stories. Authors can import a story, play through it and undo interface changes in the browser.'],
  'project-0bdd0346f0e4b3c08fa7': [2263449743, 'A dubbing coordinator can compare two scripts by line ID, confirm additions and cuts even when the line count stays the same, then export a pickup list for each character.'],
  'project-3aa3e2afac37617ff4e6': [268929407, 'According to its listing, this freight checker uses parcel weights and contract rates to separate base and excess charges. Sellers can send discrepancies to their courier for review.'],
  'project-79ea79f0bcac0ababfaf': [163568677, 'In the Aelunae demo, an organizer can dictate a venue change for the poster and invitation, leave the sign-up form intact and review each file.'],
  'project-f34ead4b74ff0f698149': [1090958896, 'According to the directory, residents can upload a room photo, choose a style and preview a renovation or furnishings for an empty room. A slider compares the designs.'],
  'project-a6f538ea140ddf387457': [314051567, 'AIGC Ultra Prompt shows video creators how different models interpret the same starting image and prompt. The listing says prompts can be copied and edited without signing in.'],
  'project-c266e6662d4b15e070fa': [2749272749, 'The listing describes how parents can bring a crayon drawing to life. Upload a photo, choose a dance or wave and watch the character in a five-second square MP4.'],
  'project-12e8e16399a4d9df8ab0': [3008684512, 'In Bookillion, readers have 25 seconds to guess a book or character from clues. According to the listing, the rarer the answer, the farther the rocket flies.'],
  'project-892ab6bd8d01f1499182': [3592577904, 'The listing describes a shared birthday cake that friends decorate remotely. On the day, the recipient blows out the candles and opens gifts containing personal messages.'],
  'project-b49206291d78ea83a50e': [1837791675, 'Expense reviewers can compare a scanned invoice with its document text and use the report to locate discrepancies in the original.'],
  'project-33c39382d39b31e361ff': [1532329659, 'Pass a phone around and record a catchphrase. A second player imitates the reversed audio, then everyone listens to the imitation backwards and guesses the phrase.'],
  'project-1e20ed78942043718789': [3719644744, 'In magpie, developers can trace changes in Claude Code and Codex costs to a project or model and see which subscription is expected to run out first.'],
  'project-04671fa132025c96b4ad': [2969962808, 'Operators can compare IP location records, upstream networks and reverse DNS on one page to check conflicting residential and data center classifications.'],
  'project-5c6599bff1220c957018': [538845202, 'Press X during a screen share to keep annotations visible while clicking through to the underlying page.'],
  'project-edbafd6d1ab3d8a32cda': [4202788377, 'Select two CSV files and identify the order and amount columns. MatchSheet traces mismatches back to individual rows even when the totals agree.'],
  'project-8f38dfedc9090b3cf9e8': [973257565, 'According to the directory, comic readers can compare character records and issue references, then build their own rankings.'],
  'project-36a2eea308e78624cf7b': [2199975894, 'Designers can swap one product in a poster or separate an aligned transparent foreground and a filled background for editing in Figma or Photoshop.'],
  'project-e5a93753664414d73689': [3726496346, 'Editors can search text burned into a video, locate the corresponding timestamps and export editable SRT or WebVTT subtitles.'],
  'project-eee06343010c715af88d': [181364198, 'Panora remembers column counts for different window sizes. Compare several sources side by side on a wide display or read summaries in a single column on a narrow one.'],
  'project-8e2672a850dba277d69d': [2039518762, 'Reviewers can inspect the PDF producer, saved revisions and signature count in a browser without uploading a statement.'],
  'project-2ce6aeb906e59414a5df': [2718374305, 'Players can revisit games for free in a browser without registering and save progress even in the middle of a jump.'],
  'project-cf696110908d779fd5fd': [4133326146, 'On Windows, developers can map GET parameters to SQLite columns, preview JSON and export a single-file API that uses only the Python standard library.'],
  'project-3159e50c9137ec68326c': [1394553050, 'Developers can switch worksheets, search cells and filter matching rows in an IntelliJ-based IDE while checking code against Excel data.'],
  'project-f83141d7adc218a57c2b': [930015201, 'On Android, developers can run a roundtable where AI participants research a technical proposal, write code and review it in sequence, each with access to the earlier discussion.'],
  'project-4abd17624a19874aaa43': [1988888949, 'According to the listing, gift buyers can edit lyrics and mark name pronunciations for free before ordering a personalized song and a digital record card with a scannable code.'],
  'project-2f85e4fda30046c6e04c': [572877385, 'The portable Windows app replaces text in poster templates in batches and exports layered PSDs alongside PNG previews.'],
  'project-281a195fa120b3ece694': [2778113157, 'Editors can merge aligned Chinese LRC and English SRT tracks locally in a browser, remove duplicate lines and trim overlaps before exporting bilingual subtitles.'],
  'project-483fdb3c5ce0b52a0f43': [256915366, 'Safari users can save authorized videos, transcribe and translate them offline, then click a subtitle to replay the original audio.'],
  'project-7fa867cd491697c74af4': [700217351, 'Developers can style landing pages and reports with Midnight, then use Close-Up to turn three interface screenshots into a demo with click and zoom effects.'],
  'project-37c5286495911814952e': [1049526885, 'Click a bar in the 14-day Mac usage chart to break down daily Claude Code and Codex token use and estimated costs by project and model.'],
  'project-f1bcfb01b1ecae09c4c1': [1443558095, 'Paste redacted OpenAI or Claude receipts locally to compare two API price schedules and estimate how many fewer cache hits would erase a saving.'],
  'project-8612c3ba7fda39e43191': [1811303755, 'This Mac menu bar tool brings familiar Vim commands for changing words, deleting lines and repeating edits to notes and web forms.'],
  'project-a6d586829a84c5bd3bb7': [2699385533, 'According to the directory, players move from one word to another by changing one letter per step, then compare their path with a reference length.'],
  'project-8bfd2c74eb9d6216adfe': [2617984958, 'The v0.2.0 notes describe checking branch paths and uncommitted changes across Git worktrees in IntelliJ before opening the chosen directory in a new window.'],
  'project-28138470d12521e43b3a': [656777795, 'Dig through a hillside to redirect a lake, build circuits and start fires in a pixel world where heat and electricity travel through 86 materials.'],
  'project-dc2e03d17282447f0093': [158493517, 'Watch an autopilot approach a coastal runway, then use the keyboard to fly through five guidance rings and land.'],
  'project-d1bd86ab0c95618e02b0': [1137422129, 'The listing describes an offline quiz tool where learners paste exercises, answer before seeing explanations and save a web page to resume later.'],
  'project-3957d5e1c91fe0a5b7b7': [2441332514, 'Mahjong players predict which of two plays leaves more winning tiles, then check whether the tiles already visible change the answer.'],
  'project-db731738607bbcaec254': [3889666578, 'When the lights return, players try to spot which of twelve stalls changed its goods. Play on a phone or hold up answer cards in front of a shared screen.'],
  'project-b2d5ec5cf4e585f4b8fa': [1774047882, 'Home bakers can calculate purchases from recipes and stock, separate purchase costs from ingredients used and export a quote that omits internal costs.'],
  'project-fa65e8b2c651843f439c': [688688366, 'According to the listing, marketers can turn one product brief into draft copy and video scripts for five platforms, with a separate compliance check for each version.'],
  'project-0c1446ab737b1cbd13cb': [3299285930, 'The listing describes a WeChat mini program where cat lovers can map encounters with street cats, create profiles for their own cats and share updates with other owners.'],
  'project-0d87980994c148308f7c': [3691360243, 'Woodworking beginners can take apart a Ming-style round-backed chair in a browser. A cross section reveals which piece of wood blocks a tenon as they try to remove it.'],
  'project-2a810d11fe4025cd15e0': [1120784998, 'According to the directory, this desktop tool archives a creator’s videos from a profile link and lets users subscribe to future uploads.'],
  'project-2f31625b28801fde7e75': [2727722326, 'Editors can preview a mixed Chinese and English headline at 241 column widths to catch numbers breaking away from their units, even when the narrowest and widest layouts look fine.'],
  'project-2f9fc9d11af52f9a668d': [1235607016, 'Compare AI tools for meeting minutes before signing up. Check access from mainland China, free transcription limits and how well each option captures action items.'],
  'project-303bb0e6845370009e23': [1289859544, 'The listing describes a browser tool for setting line spacing and generating a PDF locally with two A5 notebook pages on each A4 sheet.'],
  'project-350b9440c0612ac55c8f': [128100599, 'The official toolkit describes local browser checks for discrepancies between numeric and written bids, mismatched totals, leftover template text and traces of authorship in anonymous tenders.'],
  'project-35684c86ab3627eaf9b4': [2245585642, 'English learners listen to a sentence, read a Chinese cue and type each word. Highlighted letters pinpoint spelling errors.'],
  'project-48d8a723f3485e39d08b': [2313569908, 'According to the directory, creators comparing AI tools for commercial work can check access from mainland China, free allowances, licensing and watermarks before choosing a tool.'],
  'project-5b66308f81ecebc26b78': [2827686570, 'Students can search for winning entries related to a proposed topic, compare a team’s presentation with its technical documentation and verify the award by competition and year.'],
  'project-5c8c386e8c950756bd43': [2685156311, 'Store staff can generate barcode and QR labels in spreadsheet quantities while preserving leading zeros, keeping product codes such as 00123 and 123 distinct.'],
  'project-70c32b867623e79027ae': [3735594679, 'According to the listing, interviewers can trim audio, transcribe it and generate subtitles in the browser without uploading the recording. Offline use is available after the first file.'],
  'project-7652e10987c5d03e5b9f': [2623230942, 'Players filter board games by group size and available time, then invite friends to a room or play against a computer.'],
  'project-77f83a36e9c43c168bc5': [1603769496, 'Before sharing an original photo, drop it into a browser to check for GPS coordinates in its EXIF metadata without uploading the file.'],
  'project-91f974d0f7592cdf5c9e': [2724860348, 'According to the listing, editors reviewing a moved shot offline can save matching timestamps, screenshots and revision decisions for both cuts and return to the same frames later.'],
  'project-e7b8209a22df3d956682': [2794072320, 'The listing describes an offline prize draw for a large screen. Import an Excel roster, redraw for absentees, resume from a backup on another computer and export a prize collection sheet.'],
  'project-0224c859ee23cb70bdf5': [2509077677, 'When several customers share model capacity, operators can issue individual keys, set rates and bill each prepaid balance according to token usage.'],
  'project-02f3e46528ed1cf4eefa': [2180059120, 'Developers can give an AI agent a publishing prompt to launch a web game that friends can try in a browser without installing a client.'],
  'project-04e3b9289d57e8f61c72': [2613591416, 'The enhanced Android edition of this open-source tool lets users describe an app, test and revise it on the same phone, then package a standalone APK.'],
  'project-072131f2b2e8b818abd5': [920430145, 'Developers can filter online hackathons by interest and check registration deadlines separately from submission dates before confirming eligibility with the organizer.'],
  'project-0dc0b250018a0c2f5f83': [868297685, 'The directory describes a one-click tool for turning a portrait or pet photo into a dance animation. A TLS connection to the official site failed during review, leaving the animation details unverified.'],
  'project-179a47a471bed9c715ee': [2811142209, 'The December 23 listing says Southeast Asian TikTok Shop sellers can connect unlimited stores for free, manage orders, check stock and print shipping labels in one dashboard.'],
  'project-1ab7d003e0fdb67bf562': [357513045, 'AI creators can find software and skills for their devices, recruit teammates, divide tasks in a shared workspace and submit and confirm deliverables.'],
  'project-21d066d459aaf5adf4b0': [1450026920, 'Compare eight nail shapes by length, maintenance and appearance, then answer three questions for a recommendation based on hand shape and everyday habits.'],
  'project-26bc26ecbbaaae820cf7': [4204621908, 'After checking websites and devices, a small operations team can see status on a dashboard and network map and export an HTML or Excel report.'],
  'project-301fe63d619b8196db42': [2187747259, 'This parody voting game turns portraits and a six-position slider into mock divinity ratings for AI personalities. Players can boost or demote a figure and vote with others.'],
  'project-33d11c03536ecc9c0e90': [1033535547, 'A self-hosted music service lets members organize tracks centrally, play music and share libraries with other users on the same server.'],
  'project-35a0b3e7e98d9c87b578': [3518213034, 'The listing describes local indexing of policy documents in PDF, Word and Markdown. Employees can ask a private language model about specific clauses without sending the originals to the cloud.'],
  'project-4e938a0e249326b014ec': [1664082968, 'The Windows tray shows the lowest battery level across connected accessories. Hover to check individual Bluetooth and 2.4 GHz keyboards, mice, headphones and wireless microphones.'],
  'project-5ff37dcb1cd082173842': [2224779801, 'According to the listing, sellers can use reference images to generate product photos, fashion shots and short clips that aim to preserve product shapes and labels.'],
  'project-6183b068911f469bd1d0': [2234065625, 'The directory describes a site where visitors can talk privately with one of 18 AI companions or request an original song based on the mood of the conversation.'],
  'project-63aad093287bb5cf4d20': [1250930808, 'Developers can edit remote code over SSH, debug with breakpoints and resolve Git conflicts with a three-way merge in one desktop workspace.'],
  'project-65625285a1094c3b4a71': [1072968189, 'Before a transfer, users can check an address against the intended network in a browser, spot overlapping formats and review memo or tag reminders.'],
  'project-68bfbf13b8a9fc70c0bc': [1105319595, 'Project teams can turn a chat message into a task, attach a shared document and schedule delivery on a Gantt chart.'],
  'project-69006dbc12f9b31ece55': [2198028131, 'Chinese-speaking Telegram users can type @xiasousouBot and a keyword in the current chat to find public groups or news.'],
  'project-72b70889b2c8539b69c4': [104478963, 'Android users can check AirPods battery levels in notifications and switch noise cancellation from the home screen on compatible Android 17 or newer devices.'],
  'project-751ce59c248b440c8e4c': [1445588816, 'Site owners can compare ping latency, DNS results, page responses and certificates by region and network operator to investigate access problems.'],
  'project-7bf8b81500d790b320aa': [2446829911, 'Visitors can ask a free AI fortune-telling service about topics such as names, birth times and colors.'],
  'project-7f818aa711d915467328': [3819629332, 'Merchants can compare cartons by dimensions and weight limits, calculate shipping and packing costs for each box and create a customer quote that hides internal costs.'],
  'project-81f08272f9c59fca2a7a': [4050490426, 'When builds get faster but queues persist, this tool reads design notes and logs in Codex or Claude Code to identify waiting time hidden by averages.'],
  'project-828a05de13f50d2392e5': [4133821931, 'In a Feishu group, operations staff can ask an AI assistant to check orders within their permissions, preview a batch update and confirm it on a card.'],
  'project-8e155e16d70eb3c7e07a': [3053967591, 'Store accountants can paste orders and settlement data from Excel, reconcile refunds, fees and deposits offline by store and order number, and inspect possible duplicate payments.'],
  'project-927bf4c836548959a008': [3533551348, 'Aquarium owners enter tank dimensions, arrange rocks, driftwood and plants to scale in 3D and consult species guides to plan setup and care.'],
  'project-95410b03cd277f7aa918': [4129170324, 'At the planning stage, homeowners can turn room photos, exterior shots or floor plans into renovation previews, 2D layouts, 3D renderings and panoramas.'],
  'project-9cc5958488a19ab8f445': [3625852178, 'Developers can ask a coding agent with the RockDesk skill to run a build on an authorized computer and check the result using the exit code.'],
  'project-a032e8ae1e0b259502f7': [4195971220, 'Developers can locally replace secrets in code, logs or environment files with numbered placeholders before asking an AI for help, then restore the values locally in its response.'],
  'project-a1dc9cd53da53c0cd0e4': [3483382513, 'A client connects an internal application to a public gateway when its host lacks a public IP address. An existing frp client or server can remain on one side.'],
  'project-a436f114db4dafae1e2f': [3557735261, 'According to the project description, learners can divide PDF lecture notes into sections and check comprehension with questions and explanations after each section.'],
  'project-af04d00acfa729103a2e': [3528737947, 'Users can compare in-stock renewal offers by account type. Developers evaluating API providers can inspect hourly availability and cache measurements.'],
  'project-af5abf8d4a21e62fa933': [513153891, 'The developer describes quick games that run without registration on a phone or computer, with QR links to WeChat mini games.'],
  'project-bad36d53ed96091d9aaa': [3365611976, 'Indie developers can give START.md to a coding agent to simulate sign-up, credit charges and refunds after failures locally without Docker.'],
  'project-bb73957910dc1f0cdae6': [3555708417, 'Parcel notices copied from messages or forwarded by shortcuts become large pickup codes grouped by collection point, ready to show one at a time.'],
  'project-bfc679eb26481ca54605': [4000601808, 'Friends splitting an order with different item prices can allocate discounts proportionally and share a receipt image with the group.'],
  'project-c54042f284273a1985a5': [4221693492, 'English-speaking cooks can shop in Western supermarkets and follow home-style Chinese recipes with ingredient substitutions, bilingual terms and photos of each cooking stage.'],
  'project-ef358ab8387eb61f397c': [2417024467, 'According to the directory, Android and desktop users can back up files to their own NAS for free and restore deleted photos or earlier file versions.'],
  'project-f278129ea418b78095e1': [399427008, 'A Chinese history timeline changes its map with the selected year. Readers can retrace troop movements and confrontations in the Battle of Red Cliffs step by step.'],
  'project-ceeedf3c7a543512de44': [3295806801, 'Enter the same measured PM2.5 concentration for different durations, such as a one-hour commute and eight hours outside, to compare rough cigarette-equivalent exposure estimates at population level.'],
  'project-c5736daeec4434c2ef76': [3875093657, 'Developers can browse tools for custom crawlers, no-code collection or web data for AI, filter by language and open-source status, and save a shortlist.'],
  'project-1263c9ec76cce87a3c14': [895060718, 'According to the listing, finance teams can archive PDFs from Odoo backups by company, vendor and posted bill to distinguish files with the same name.'],
  'project-f3f29e261fadf8535446': [4221398120, 'The directory describes local extraction of messages and replies from an osTicket SQL backup, with CSV for individual messages and JSONL for ticket conversations.'],
  'project-c43db8ed23d10f3720c6': [2749431132, 'Support teams can combine CSV files from one Zoho Desk backup by ticket ID, read public replies and flag discrepancies in row counts.'],
  'project-c7cb60c8be19c4b8827d': [2414685887, 'According to the listing, finance staff can distinguish identically named invoice PDFs by their local paths when reviewing originals from different vendors.'],
  'project-4323c802966cad71e490': [185340010, 'With the free core features of this Mac viewer, photographers can browse a folder with the arrow keys, mark selections and deliver copies while keeping originals in place.'],
  'project-213c2b806817dfc3fb0d': [304452836, 'The directory lists scrolling screenshots, annotations, recording and GIF export for Mac users illustrating a long page or sequence of actions.'],
  'project-7899fb5dc2d7e567d2fd': [3384752104, 'The listed trial compares two simulated rounds of 12 bills each, one manual and one assisted, to check time spent, missed errors and false alarms.'],
  'project-1328e4bce075a84db95a': [1168631980, 'Mac users can search for text inside earlier screenshots and paste a recovered image into a document after the clipboard has changed.'],
  'project-a7ad216dc668467bdc71': [2255620523, 'This site offers a free local browser scan of a frontal photo and shows the geometric ratios behind its symmetry, eye, jaw and facial harmony scores.'],
  'project-5ab626007ff6e4a53989': [2312553091, 'Streamers can upload character artwork, align the eyes and mouth, preview speech and blinking with a microphone and export four transparent PNG states.'],
  'project-c0c9aeef792c4217b349': [3489130708, 'Writers can preview Markdown, highlight passages and keep private review notes in the app without adding them to the shared Markdown file.'],
  'project-33aadeaa556aa6abfdbd': [2452696960, 'The listing describes a no-registration toolkit where freelancers can estimate late fees and use example wording to draft payment reminders.'],
  'project-f4b129fe3e4f8a689939': [1823868477, 'Set a monthly budget on an iPhone and log payments by voice or screenshot. The home screen shows today’s allowance after earlier savings and overspending.'],
  'project-e3c0db5bd4458993d7af': [2604484894, 'Press Option–Space to bring an AI chat and reference documents over a full-screen Mac report, then press again to put them away.'],
  'project-b9bbf624d7b36e506ec7': [1168796780, 'Writers can pin images, notes, PDFs or web pages above other Mac windows to keep sources visible while drafting.'],
  'project-204646b2ee27bfc2cede': [3116295827, 'Choose a pixel-art window and rain sounds to start a five-minute writing session, or use the stopwatch to track an open-ended one.'],
  'project-b50d329d2c12c6d7b563': [3140187505, 'Software founders can compare public prices and plan limits for similar sites and apps to decide which reasons for upgrading to explore in customer interviews.'],
  'project-fda47a7b95611da6a965': [2384698265, 'The directory describes a browser tool for plotting experimental results and enzyme kinetics locally from Excel or CSV files without an account.'],
  'project-f4fd2ed4d6437edeb11f': [3807059139, 'According to the developer, streamers can transcribe clips locally, review bilingual subtitles, stack the presenter and screen vertically and export separate sizes for three video platforms.'],
  'project-c405202cb73a47a01bbf': [3869769050, 'The official site describes removing burned-in subtitles in a browser and filling the obscured background with AI before adding a new translation.'],
  'project-96e2fc4b7392e97e9a56': [3093588982, 'After local transcription, AI extracts meeting tasks, owners and deadlines. Click the timestamp alongside an action item to check what was actually said.'],
  'project-38783a4ff0390073301b': [3409735996, 'Shoppers can enter a price, discount and tax rate to check savings, tax and the final amount on a receipt, then inspect the formulas.'],
  'project-ea73fabdebc50e573541': [3671258023, 'The listing describes a landscape-themed directory with free access to more than 700 website links and no registration.'],
  'project-5ed9df341ea15443c70d': [1116794878, 'Shipping staff can match two dispatch lists by line item ID and follow the original row numbers in an Excel review sheet back to the source.'],
  'project-26a714f8fd8ad756e859': [1368087329, 'One Mac menu bar panel shows adjusted workdays, the day’s schedule and a Pomodoro timer for individual tasks.'],
  'project-3dab9a34567ae055d0c7': [2068768707, 'The listing describes a party game for three to ten people using one phone. Players guess someone’s preference and reveal their choice with one or two fingers after a countdown.'],
  'project-83b96b1e35b7c9d91df8': [1363228516, 'Three bilingual questions on one printed sheet let three to ten wedding guests guess a tablemate’s choice and reveal their answers simultaneously.'],
  'project-6c40c05c67f12f925efa': [233793792, 'People with several external drives can look up a file first and connect the indicated drive instead of checking each one in turn, according to the directory.'],
  'project-8cfa1648d0d8d9cc0790': [11185546, 'The listing describes a mobile strategy game in development. Spend 20 coins on staff and relics, then tap to focus attacks or double-tap to let each defender choose a target.'],
  'project-dd2c4edc817e73c1e6d1': [165047230, 'Craft shop owners can use three sample patterns to calculate bead counts by order and color, then check shortages against a shared stock offline.'],
  'project-f09ad366fdb55f42ed6b': [249259838, 'The directory describes a free printable attendance sheet for 15 people, with month selection and separate morning and afternoon entries. No sign-in is required.'],
  'project-ffd52afba954a352e4e7': [2703312992, 'On iPhone and iPad, review on-device AI suggestions for burst photos, swipe to mark unwanted images and check the batch before confirming deletion.'],
  'project-6b225340cb39e131677c': [2385087331, 'According to the listing, agencies can extract itineraries from documents for quotes, let guides photograph receipts and calculate gross profit for each tour.'],
  'project-0318a6880e3c09b3d7ac': [990341530, 'The listed browser extension lets Xiaoyuzhou podcasters compare daily plays and subscriptions against archived promotion notes.'],
  'project-f8dce144f69c44479559': [2206956742, 'Instructors can mark a sequence of clicks on screenshots for offline practice, then use voluntarily returned records to identify mistakes and create targeted exercises.'],
  'project-99a169d3758093bb9430': [552434382, 'The directory describes a math practice site for primary and middle school students. Five similar questions help students locate the step they got wrong without signing up.'],
  'project-01d5ebea51e865e3bcf6': [4011424892, 'Mac users can select a running Firefox window on a local Ubuntu computer and continue with the same tabs and session. Firefox stays open on Ubuntu after disconnecting.'],
  'project-483dd518f4e54477eca5': [2681700160, 'The listed game combines idle progress, card packs and crafting recipes to help collectors fill a catalog of 488 species variants.'],
  'project-b0b662634c511ae54330': [3965672462, 'According to the directory, graduate applicants can compare their research questions with recent papers from potential supervisors and track outreach.'],
  'project-07eb45eb1cd7db7a87f3': [1967161333, 'In the announced mobile game design, players can no longer change the six guards once arrows are in flight, but can drag a magical flame to intercept them.'],
  'project-8c1a0d6a4c34ed20b47e': [4274464514, 'Designers can compare seven open-source options for photo editing, vector drawing and PDF work by use case, platform and development stage without signing in.'],
  'project-75417f4065bae946f470': [1031668620, 'The directory describes creating a Minecraft skin from text or a photo, checking it on a 3D model and refining individual pixels.'],
  'project-52fcf3cc1218ff08b8e9': [3060048817, 'Viewers can browse Chinese AI shorts and motion comics by theme and follow links to the Huangtao channel without knowing a title in advance.'],
  'project-e30754d5cb312ca15288': [230478343, 'Players can look up an enemy, select a stage multiplier and see adjusted health, attack power and damage per second without doing separate calculations.'],
  'project-19609fe83e98c662623d': [470887505, 'In Codex for Windows, a bar above the prompt shows conversation context usage and the weekly account allowance used. Click it to see when the allowance resets.'],
}

export function introduction(id: string, source?: string) {
  const entry = introductions[id]
  if (!entry || !source) return ''
  return fingerprint(source) === entry[0] ? entry[1] : ''
}

// Detect changed editorial text, including non-BMP characters, in both runtimes.
export function fingerprint(source: string) {
  let value = 0
  for (const char of source) value = (value * 31 + char.codePointAt(0)!) >>> 0
  return value
}

interface Edition {
  generated: string
  heading: string
  title: string
  summary: string
  limitation: string
  fingerprint: number
  findings: Record<string, { fingerprint: number; text: string }>
}

export const claimGroups = ['business_findings', 'technology_findings', 'social_findings',
  'cross_perspective_findings', 'watch_signals', 'counterevidence'] as const

const reports: Record<string, Edition> = translations

export function edition(report: MacroReport) {
  const entry = reports[report.report_id]
  if (!entry || entry.generated !== report.generated_at || report.validation_status !== 'validated' ||
      !report.executive_summary.trim() || report.report_type === 'weekly') return undefined
  if (fingerprint(JSON.stringify([report.title, report.executive_summary, report.period_start,
    report.period_end, report.limitations])) !== entry.fingerprint) return undefined
  const seen = new Set<string>()
  for (const key of claimGroups) {
    for (const claim of report[key]) {
      const finding = entry.findings[claim.claim_id]
      if (!finding?.text?.trim() || seen.has(claim.claim_id)) return undefined
      const source = [key, claim.headline, claim.statement, claim.caveats, claim.project_ids, claim.limitations]
      if (finding.fingerprint !== fingerprint(JSON.stringify(source))) return undefined
      seen.add(claim.claim_id)
    }
  }
  return seen.size === Object.keys(entry.findings).length ? entry : undefined
}

export function hasTranslation(id: string) {
  return Object.prototype.hasOwnProperty.call(reports, id)
}
