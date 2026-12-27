# Fish Bot

This is a small Windows program that fishes for you at the winter lake in The Strongest Battlegrounds on Roblox. It looks at your screen the way you would: it sees the prompt and throws the rod, waits for the red exclamation mark, clicks, and keeps the green bar on the fish until you catch it. Then it does it again.

It doesn't touch the game's files or memory. It only reads the picture on your screen and presses the same keys and mouse button you would press.

![The Fish Bot window](window.png)

(The numbers in the picture are only an example.)

Please read the part called "What can go wrong" before you use it. The short version is that macros can get your account punished, and that's a risk you take yourself.

## What you need

You need a PC with Windows 10 or 11, the normal Roblox app for Windows, and an internet connection the first time you start the bot. It takes about 250 MB of space once it's installed.

It runs on Python, but you don't have to know anything about that. If Python isn't on your PC, the bot tries to install it for you.

It won't work on a phone, a Mac or a console.

## Installing it

Go to the [Releases page](../../releases/latest) and download `Fish.Bot.zip`.

Find the file in your Downloads folder, right-click it and choose Extract All. Put it in a folder you plan to keep, like Documents, because the bot stays in that folder and stops working if you move it later. Don't open the bot from inside the zip. It has to be extracted first.

Open the extracted folder and double-click `Fish Bot.bat`. Windows may show a blue box saying it protected your PC. That happens with small programs downloaded from the internet that nobody paid to have signed. If you got the file from this page and you're comfortable running it, click More info and then Run anyway. If you're not sure, all the code is here for you to read first.

A black window opens and installs what the bot needs. This usually takes a minute or two, and longer if it has to install Python too. When it's done, the Fish Bot window appears and there's a Fish Bot shortcut on your desktop. Use that shortcut from now on.

If the black window says it couldn't install Python, get it yourself from [python.org](https://www.python.org/downloads/), then double-click `Fish Bot.bat` again.

## Updating

Close the bot, download the new zip, and extract it into the same folder as before, replacing the old files. Your settings stay as they are. Open the bot from the same shortcut. The number at the top of its window tells you which version you have.

## Your first fish

Join the game and walk to the lake. Stand close enough to the water that the little box with the letter E and the word Lake shows up. Put the camera behind your character, looking at the water, and make sure Shift Lock is off. The bot finds your own fishing bar by where it sits on the screen, so the camera matters. If your camera is very far away, the bot zooms in a little after the first bite, because the bar is too small to play from there.

Now press F6, or click Start in the bot's window. It throws the rod and you can let go of everything. Keep your hands off the mouse and keyboard while it's throwing or catching, otherwise you'll be fighting it.

Press F6 again to pause and F7 to close it.

The bot's window shows up normally in screenshots, clips and streams. Keep it to the side of the game if you can. The bot can still fish with its window on top of the bar, but it reacts more slowly then.

If it catches a present with an Open Present button, it's built to open it and go back to fishing. It never presses the Gift button next to it, since that would give your present away.

## Using your PC while it fishes

You can go and do something else, and Roblox can sit behind your other windows or be made small. The bot keeps watching it from there.

There's one catch. Roblox only listens to the mouse and keyboard when it's in front, so the bot has to bring it forward for a few seconds every time it throws or catches. After that it puts you back where you were. If you happen to be typing at that moment, some of your letters will go into the game.

If that annoys you, open Settings and turn off "Fish while I use other windows". The bot will then only work while Roblox is in front.

On some PCs Windows doesn't let the bot see or control Roblox well from behind other windows. If it keeps failing, it stops switching and asks you to click into Roblox and stay there. It carries on as soon as you do.

## Settings worth knowing about

Every throw pushes your character back a tiny bit, and after a long time you end up too far from the water. Turn on "Step forward now and then" to fix that. Start with the short step it comes with and watch the first few, so you don't walk into the lake.

You can also make it stop by itself after a number of fish or minutes, change the F6 and F7 keys, turn the sounds off, and switch everything to Arabic.

If the green bar runs away from the fish instead of following it, turn on "Bar moves the wrong way".

## What can go wrong

The big one is your account. Macros may break the rules of Roblox or of the game, and you could be kicked, lose your progress or be banned. Nobody can promise you that won't happen. If losing the account would really hurt, don't use this on it.

On a public server other players can attack you while you're away. If you die, the bot can't find its way back to the lake. It will make a sound and ask for help.

If "Step forward now and then" is on and the bot loses sight of the lake, it takes up to three small steps forward to look for it. Leave that setting off if you're standing somewhere you could fall.

If someone stands right on top of you while you both fish, the bot can mix up your bar with theirs. Move a few steps away from people.

It saves pictures of presents, and of the screen when it gets stuck, in its own folder on your PC. They can show other players' names, so look at them before you post them anywhere. The bot doesn't send anything to anyone and never asks for a password. If a copy of it ever asks for your Roblox password, it isn't this one, so delete it.

Only download it from this page. Anyone is allowed to change the code, which also means someone could put something nasty in their own copy.

## When it doesn't work

If the bot does nothing, check that the E box with the word Lake is on your screen and that the camera is behind you. If it throws the rod but ignores the red mark, scroll your mouse wheel to bring the camera closer. Color filters, HDR and shaders can also change the colors it looks for, so try turning those off.

If nothing reaches the game at all, make sure Roblox isn't running as administrator. Windows doesn't let a normal program press keys in one that is.

If it says it needs help, catch one fish yourself and it should carry on.

If the window never opens, delete the folder called `.venv` inside the bot's folder and double-click `Fish Bot.bat` again. That installs everything fresh.

If you're still stuck, open an issue here and say what the bot's window said when it stopped. If there's a file called `error.log` in the folder, paste what's inside. A picture or a short clip of the problem helps the most. Before you paste the file, remove your Windows user name from it.

## Removing it

Close the bot, then delete its folder and the desktop shortcut. If the bot installed Python for you and you don't want it, remove that from Windows Settings under Apps.

## Changing the code

Go ahead, that's why it's here. `fish_bot.py` does the seeing and the fishing, and `window.py` is the window with the settings and all the text. After you change something, run `Fish Bot.bat` once in your copy of this project so everything is installed, and then `.venv\Scripts\python.exe test_fish_bot.py`. It plays simulated fish and checks that the main parts still work, without needing the game open.

The bot has mostly been tried on one PC with a 2560x1440 screen, both full screen and in a small window. If it struggles on yours, a screenshot in an issue helps a lot.

You can use, change and share it under the [MIT License](LICENSE). It isn't made by or connected to Roblox or The Strongest Battlegrounds.
