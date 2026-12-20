# NeuroDesk AI action registry

75 registered handler families, 567 example utterances. A family can handle several operations. This count includes navigation, clarification, responses and controls.

The pattern lists accepted forms after normalization. Named groups are extracted slots. Other values are parsed and checked inside each handler. Review and cancellation flags are family-level hints. Specific operations can require dialogs. A dispatch or queued request has no verified success guarantee.

ID | Handler | Permission | Review | Cancel | Named groups | Pattern
---|---|---|---|---|---|---
page.0 | app.commands.<lambda> | local | False | False |  | `(?:show\|open) (?:the )?dashboard\|return home`
page.1 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:jarvis\|chat\|ai assistant)`
page.2 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:voice settings\|voice assistant\|jarvis voice)`
page.3 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:the )?file manager`
page.4 | app.commands.<lambda> | local | False | False |  | `show documents\|open document assistant`
page.5 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:the )?system monitor`
page.6 | app.commands.<lambda> | local | False | False |  | `(?:show\|open) (?:my )?(?:reminders\|tasks)`
page.7 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:automations\|workflows)`
page.8 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) developer tools`
page.9 | app.commands.<lambda> | local | False | False |  | `show your memory\|open (?:jarvis )?memory`
page.10 | app.commands.<lambda> | local | False | False |  | `(?:show\|open) utilities`
page.11 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) activity history`
page.12 | app.commands.<lambda> | local | False | False |  | `(?:open\|show) (?:jarvis )?settings`
app.exit | app.commands.exit_app | stop owned jobs | True | False |  | `exit completely\|quit neurodesk ai`
page.action | app.page_actions.dispatch | page controls | False | False |  | `customize\ dashboard\|copy\ last\ answer\|read\ last\ answer\|open\ containing\ folder\|choose\ screenshot\ folder\|create\ zip\|open\ a\ document\|next\ document\|read\ aloud\|summarize\ document\|load\ selected\ note\|export\ notes\|toggle\ pin\|new\ task\|edit\ selected\ task\|edit\ routine\|copy\ favorite\ link\|copy\ project\ output\|edit\ memory\|refresh\ memories\|preview\ qr\|save\ qr\ code\|record\ lap\|open\ help\|open\ troubleshooting\|show\ licenses\|open\ data\ and\ logs\|show\ confusion\ matrix\|open\ microphone\ permissions\|analyze\ resource\ sample`
identity | app.commands.<lambda> | local | False | False |  | `who are you\|what is your name\|introduce yourself`
software | app.commands.<lambda> | local | False | False |  | `what software are you part of\|what is neurodesk ai`
greet | app.commands.<lambda> | local | False | False |  | `hey jarvis\|hello\|hi\|good (?:morning\|evening\|afternoon)`
thanks | app.commands.<lambda> | local | False | False |  | `thank you\|thanks(?: jarvis)?`
confirmation | app.commands.<lambda> | local | False | False |  | `yes\|no\|confirm\|approve\|go ahead`
repeat | app.commands.repeat | local | False | False |  | `do that again\|repeat that`
history | app.commands.history | local | False | False |  | `go (back\|forward)`
surface | app.commands.surface | local | False | False |  | `(?:show\|hide\|minimize) yourself\|open the main window\|(?:show\|hide) (?:the )?floating assistant`
mode | app.commands.mode | local | False | False |  | `(?:enable\|disable) (?:silent mode\|focus mode\|low ram mode\|animations\|dark mode\|light mode\|private mode\|offline mode)\|go to sleep\|enter standby mode\|standby\|enter deep sleep\|mute microphone\|goodbye`
system | app.commands.system | local | False | False |  | `system check\|is my laptop charging\|how long has my laptop been running\|how much storage is remaining\|which application is consuming the most memory\|(?:(?:check\|show\|tell me\|what is\|what's\|how much) )?(?:(?:my\|the\|current) )?(?:ram\|cpu\|memory\|battery\|system\|disk\|storage\|available ram\|free ram)(?: usage\| percentage\| level\| utilization\| performance\| stats\| status\| is available)?`
time | app.commands.legacy | local | False | False |  | `(?:(?:what is\|what's) (?:the )?)?(?:time\|date\|date and time)`
calculate | app.commands.legacy | local | False | False |  | `(?:calculate\|convert) .+`
pause | app.commands.pause | local | False | False |  | `pause(?: reading\| speaking)?\|wait\|continue(?: reading)?\|resume(?: reading\| speaking)?`
cancel | app.commands.<lambda> | local | False | False |  | `never mind\|nevermind\|stop\|cancel\|enough\|be quiet\|stop speaking\|cancel task\|cancel listening\|stop reading\|stop generation`
routine | app.commands.<lambda> | workflow | True | True |  | `start (?:coding\|study) mode\|run routine .+`
memory.save | app.commands.memory | memory | False | False |  | `remember (?!my project location$\|this note$).+`
memory.read | app.commands.memory | memory | False | False |  | `recall .+\|what do you remember about me\|what is my (?:name\|project name\|college name\|final year project\|favou?rite browser)\|where is my final year project`
memory.delete | app.commands.memory | memory | True | False |  | `forget .+\|delete that memory`
task | app.commands.task | personal | False | False |  | `(?:remind me\|create (?:a )?reminder\|set a reminder\|mark .+ complete[d]?\|snooze\|take a note\|note\|add note\|create a new note\|new note\|remember this note\|read my latest note\|show my pending tasks\|what should i do today\|list notes\|show my notes).*`
task.delete | app.commands.legacy | personal | True | False |  | `delete (?:reminder\|note) [a-f0-9]{8}`
timer | app.commands.timer | local | False | False |  | `(?:start\|set\|stop\|pause\|resume\|reset) .*(?:timer\|stopwatch).*\|timer .+\|how much time is remaining`
volume.read | app.commands.audio | device | False | False |  | `(?:what is \|check \|show )?(?:the \|my )?(?:current )?volume`
volume.set | app.commands.audio | device | False | False |  | `(?!set (?:the )?volume$)(?:set\|reduce\|increase\|decrease\|lower\|raise) (?:the )?volume(?: (?:to )?\d{1,3}(?: percent\|%)?)?\|volume (?:up\|down)\|(?:un)?mute(?: sound\| volume\| the laptop\| my laptop)?`
brightness | app.commands.brightness | device | False | True |  | `(?:set )?brightness(?: to)? \d{1,3}(?: percent\|%)?\|(?:increase\|decrease) brightness`
power | app.commands.power | power | True | False |  | `(?:lock\|restart\|shut ?down) (?:my \|the )?(?:laptop\|computer\|screen\|windows)\|restart\|shut ?down\|put (?:my \|the )?laptop to sleep`
window.close | app.commands.window | window | True | False |  | `close (?!this tab\|youtube).+`
window.manage | app.commands.window | window | False | False |  | `(?:minimize\|maximize\|restore\|focus) (?!all windows).+`
browser.close | app.commands.media | browser | True | False |  | `close this tab\|close youtube`
browser.control | app.commands.media | browser | False | False |  | `open (?:a )?new tab\|browser back\|browser forward\|refresh the page\|scroll (?:down\|up)\|(?:enter\|exit) fullscreen\|mute video`
media | app.commands.media | device | False | False |  | `play(?: it\| music\| the video)?\|pause the video\|resume the video\|(?:next\|previous) (?:song\|track)\|play the next video\|show desktop\|minimize all windows\|show all open applications\|switch to the previous application`
video.result | app.commands.media | browser | False | True |  | `play (?:the )?(?:first\|second) (?:one\|result\|video)`
web.site | app.commands.web | online | False | False |  | `open (?:google\|youtube\|gmail\|github)`
web.search | app.commands.web | online | False | False | provider, query | `search(?: (?P<provider>google\|youtube\|github\|web))? for (?P<query>.+)`
project.stop | app.commands.project | owned process | False | False |  | `stop (?:the )?server`
project.run | app.commands.project | approved recipe | True | True |  | `run (?:it\|my project\|the project)\|start (?:the )?(?:backend\|frontend)\|open codex in this project`
project.tools | app.commands.project | registered project | False | True |  | `open the project folder\|open powershell here\|open project url\|check git status\|show the current branch\|how many files have changed`
apps.refresh | app.commands.<lambda> | local apps | False | True |  | `(?:refresh\|update\|rescan) (?:the )?(?:application index\|app index\|installed apps\|applications)`
document.draft | app.commands.draft | local model and named folder | False | True | subject, place | `(?:write\|draft\|create a word document containing) (?:a \|an \|my )?(?P<subject>leave application\|internship request letter\|self introduction)(?: (?:and save it )?(?:on\|in) (?:my )?(?P<place>desktop\|documents\|downloads))?`
folder.batch | app.action_files.batch | named folder | True | False | count, items | `(?:create\|make) (?:(?P<count>\d+\|two\|three\|four\|five\|six\|seven\|eight\|nine\|ten) )?folders (?:called\|named) (?P<items>.+)`
folder.create | app.commands.new_item | named folder | False | False | kind, detail | `(?:create\|make\|add)(?: me)? (?:an? \|the )?(?:new )?(?P<kind>folder\|directory\|subfolder)(?: (?P<detail>.+))?`
file.create | app.commands.new_item | named folder | False | False | kind, detail | `(?:create\|make\|add)(?: me)? (?:an? \|the )?(?:new )?(?P<kind>(?:text \|python \|markdown )?file\|word document\|excel (?:sheet\|spreadsheet)\|pdf)(?: (?P<detail>.+))?`
file.write | app.action_files.write | recent text file | False | False | body | `(?:write\|append) (?P<body>.+?) (?:inside\|in\|to\|into) (?:it\|that file\|this file)`
item.open | app.action_files.open_item | named folder or recent item | False | False |  | `open (?:my \|the )?(?:desktop\|downloads\|documents(?: folder)?\|pictures\|music\|videos\|that folder\|this folder\|folder i just created\|that file\|it in notepad)`
item.edit | app.commands.edit_item | recent item | True | False | verb, object, dest | `(?P<verb>rename\|copy\|move\|delete\|remove\|recycle\|compress) (?P<object>it\|(?:that\|this) (?:file\|folder))(?: (?:to\|into) (?P<dest>.+))?`
clarify | app.commands.request_slot | local | False | False |  | `open\|launch\|start\|open an? (?:app\|application)\|search(?: (?:youtube\|google))?(?: for)?\|set (?:volume\|brightness)(?: to)?`
document | app.commands.document | document | False | True |  | `read (?:it\|this document\|the next page\|again\|the full answer)\|start reading\|go to page \w+\|summarize (?:this pdf\|it\|this document)\|find the word .+\|extract text from this image\|convert this text into a pdf\|merge these pdfs`
files.search | app.commands.find_files | approved folders | False | True |  | `find (?!duplicate files$\|devices$\|file$).+\|locate .+\|open (?:my \|the )?latest pdf\|show files downloaded today\|open my .+ notes`
files.results | app.commands.files | approved folders | True | True |  | `show more results\|open it\|open the (?:first\|second\|third\|fourth\|fifth\|sixth\|seventh\|eighth\|ninth\|tenth\|previous\|\d+) (?:one\|file)`
files.edit | app.commands.files | approved folders | True | True |  | `extract this zip file\|organize (?:my )?(?:downloads )?folder\|find duplicate files\|undo (?:organization\|the last file operation)`
screen | app.commands.screen | one-time capture | True | True |  | `what is on my screen\|what is displayed on my screen\|read this screen\|read the selected text\|explain this (?:error\|notification\|terminal error)\|what application is currently open\|summarize this page\|copy this text\|explain the selected code`
capture | app.commands.legacy | one-time capture | True | False |  | `take (?:a )?screenshot\|screenshot\|capture region\|read screen region`
chat.tools | app.commands.tools | chat | False | True |  | `new conversation\|refresh models\|unload model\|regenerate\|export chat\|rename chat\|attach files\|remove attachment`
voice.tools | app.commands.tools | audio | False | False |  | `find devices\|test voice\|speak (?:faster\|slower)\|change (?:your )?speaking speed`
document.tools | app.commands.tools | document | False | True |  | `compare files\|split pdf\|export document`
files.tools | app.commands.tools | approved folders | True | False |  | `approve folder\|approved folders\|recent files\|refresh files\|up one folder\|bulk rename`
workflow.tools | app.commands.tools | configuration | True | False |  | `new routine\|add favorite\|register app\|approve script\|cancel routine\|stop the routine\|routine preferences\|register project\|add memory`
screen.tools | app.commands.tools | screen | True | True |  | `capture the current window\|open my latest screenshot\|read this screenshot`
desktop.type | app.interaction.typing | focused text field | False | True |  | `start (?:typing\|dictation)\|stop (?:typing\|dictation)\|write what i say\|(?:type\|write)(?: .+)?`
desktop.control | app.interaction.control | foreground control | True | False |  | `click (?:the )?(?:save\|next\|cancel\|search)(?: button\| box)?\|open (?:the )?file menu\|select all\|copy this\|paste here\|undo\|redo\|press tab\|press escape\|press enter\|save this document\|zoom in\|zoom out\|scroll to the top\|scroll to the bottom\|backspace\|delete the last word\|undo that`
application | app.commands.launch | allowlist | False | False | name | `(?:open\|launch\|start) (?P<name>.+)`
