# Start SceneLog on a Mac

SceneLog is an ordinary Mac app with everything it needs inside. No commands,
nothing else to install, and no internet once you have it.

**You need:** a Mac with an Apple chip (M1 or newer), macOS 15 or newer, and
1 GB of free space, plus room for your videos.

## Get the app

1. On [the download page](https://github.com/hulagerushikesh/SceneLog/releases),
   press **SceneLog.dmg** (about 290 MB). The other file there, `ffmpeg`, is
   source code for programmers; you do not need it.
2. Open the downloaded file and drag **SceneLog** onto **Applications**.
3. Open **SceneLog** from Applications. The first time, macOS refuses, because
   Apple has not checked this app. That warning is there to protect you, so go
   on only if you got the file from the page above. Press **Done** (not **Move
   to Bin**), open **System Settings, Privacy & Security**, scroll down, and
   press **Open Anyway** next to SceneLog. macOS asks once more, and for your
   Mac's password. This is needed once.

SceneLog opens straight away; there is no login yet. **Try an example** on the
first page reads a short video that comes with the app, in about two minutes.

## Your first diary

1. **Bring the video from your phone.** iPhone: open it in Photos, press Share,
   **AirDrop**, and choose this Mac; it lands in Downloads. Android: use the
   cable, or Google Drive. **Not WhatsApp:** it makes the picture worse and
   loses the time the video was filmed.
2. Press **Add a video**, then **Choose a video**, or drop the video on
   the window. SceneLog makes its own copy. Files from a
   CCTV recorder (.dav, .ts and others) can be added too, several of the same camera
   at once; files that follow each other are read as one recording. This was tried on
   files made to look like a recorder's, not yet on a real recorder's.
3. **Say what you want to know:** what goes in and out of a gate, or what stops
   in one spot, and for how long.
4. **Draw it.** For a gate, click its two sides. For a parking spot or loading
   bay, click the corners on the ground.
5. **Give the camera a name** and press **Start reading**. An hour of video takes
   about 20 minutes on an M2 MacBook Air. You can use the rest of SceneLog
   meanwhile, or close the window.
6. Press **Open the diary**. It starts with the answer in one sentence, then what
   is worth a look, then a close-up of everything that came and went. Press any
   picture to watch its clip. The strip is the whole day: click anywhere on it to
   see what happened then.

**Drew it wrong?** On **Home**, press **Change the drawing**. The video is not
read a second time, so the new diary is there in under a minute. With several
files of one camera it takes about half a minute for each.

**Closing:** the red button only hides the window. **SceneLog, Quit SceneLog** in
the menu at the top stops it. A video that was being read carries on next time.

## If something is wrong

| What you see | What to do |
|---|---|
| The icon only bounces and no window comes | macOS is still at its security check. Look for a window asking for your fingerprint or password, perhaps behind other windows, and answer it. If there is none, right-click the icon, press **Force Quit**, restart the Mac, and open SceneLog again |
| "SceneLog is already open" | It is open in another window or browser page. Close that one first |
| A camera you no longer need | **Settings, Your cameras, Remove**. Its diary goes too |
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
folder.
