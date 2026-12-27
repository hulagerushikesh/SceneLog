# Start SceneLog on a Mac

SceneLog is an ordinary Mac app with everything it needs inside. No commands,
nothing else to install, and no internet once you have it.

**You need:** a Mac with an Apple chip (M1 or newer), macOS 15 or newer, and
1 GB of free space, plus room for your videos.

## Get the app

1. On [the download page](https://github.com/hulagerushikesh/SceneLog/releases),
   press **SceneLog.dmg** (about 160 MB). The other file there, `ffmpeg`, is
   source code for programmers; you do not need it. If there is nothing there yet, use
   "From the project folder" at the end of this page.
2. Open the downloaded file and drag **SceneLog** onto **Applications**.
3. Open **SceneLog** from Applications. The first time, macOS refuses, because
   Apple has not checked this app. That warning is there to protect you, so go
   on only if you got the file from the page above. Press **Done** (not **Move
   to Bin**), open **System Settings, Privacy & Security**, scroll down, and
   press **Open Anyway** next to SceneLog. macOS asks once more, and for your
   Mac's password. This is needed once.
4. **Make up a name and a password.** You use them each time you open SceneLog.

## Your first diary

1. **Bring the video from your phone.** iPhone: open it in Photos, press Share,
   **AirDrop**, and choose this Mac; it lands in Downloads. Android: use the
   cable, or Google Drive. **Not WhatsApp:** it makes the picture worse and
   loses the time the video was filmed.
2. Press **Add your first video**, then **Choose a video**, or drop the video on
   the window. SceneLog makes its own copy.
3. **Say what you want to know:** what goes in and out of a gate, or what stops
   in one spot, and for how long.
4. **Draw it.** For a gate, click its two sides. For a parking spot or loading
   bay, click the corners on the ground.
5. **Give the camera a name** and press **Start reading**. An hour of video takes
   about 16 minutes on an M2 MacBook Air. You can use the rest of SceneLog
   meanwhile, or close the window.
6. Press **Open the diary**, then **Watch** next to anything to see it.

**Drew it wrong?** On **Home**, press **Change the drawing**. The video is not
read a second time, so the new diary is there in under a minute.

**Closing:** the red button only hides the window. **SceneLog, Quit SceneLog** in
the menu at the top stops it. A video that was being read carries on next time.

## If something is wrong

| What you see | What to do |
|---|---|
| "SceneLog is already open" | It is open in another window or browser page. Close that one first |
| A forgotten password | In the menu at the top of the screen: **SceneLog, Forgot Password** |
| "SceneLog stopped" | Open it again. It carries on where it was |

**Where your things are:** the diary and the copies of your videos are in
`Library/Application Support/SceneLog` in your home folder. **To remove
SceneLog,** put the app in the Bin. To delete the diary too, delete that folder.

## From the project folder

For people who want the code. On
[the project's page](https://github.com/hulagerushikesh/SceneLog), press **Code**,
then **Download ZIP**, open it, and double-click `SceneLog.command` in the
folder. It needs Python 3.12 (it says where to get it), asks before it fetches
about 120 MB, and opens in your browser. This way has its own diary, inside the
folder, and `Forgot password` is a file there to double-click.
