# Words explained

Short explanations of the technical words in this documentation.

## Using a computer by typing

- **Terminal:** The window where you type commands. On Ubuntu it is called Terminal, and on Windows, Terminal or PowerShell.
- **Command:** One line that you type and send with Enter, such as `python3 scripts/files/tidy_folder.py ~/Downloads`.
- **Script:** A small program in a text file. You can open it and read what it does.
- **Option:** An extra word that changes what a command does. Options start with one or two dashes, such as `--apply`.
- **Path:** The address of a file or folder, such as `/home/you/videos/talk.mp4`. The sign `~` stands for your own folder.
- **Wildcard:** The sign `*`, which stands for any text. `*.mov` means every file that ends in `.mov`.
- **Exit code:** A number that a command leaves behind when it ends. 0 means that it worked. Other scripts can check it.

## Servers

- **Server:** A computer that runs day and night without a screen. You use it from another computer.
- **SSH:** The usual way to open a terminal on another computer over the network.
- **Local network (LAN):** The computers that are connected to the same router, such as those in your home.
- **Address:** The numbers by which computers on a network find each other, such as `192.168.1.20`.
- **Port:** A number after the address that says which program on that computer you want, such as 8765 for the web app.
- **Firewall:** A guard that decides which connections from other computers are let in.
- **Hash:** A scrambled form of a password. It can be used to check the password, but not to read it.
- **tmux:** A program that keeps your terminal running on the server after you disconnect.
- **cron:** The part of Linux that runs commands on a schedule, such as every night.
- **sudo:** Put in front of a command to run it as the administrator.
- **Swap:** Disk space that Linux uses when the memory is full. It is much slower than memory.

## Video, sound and pictures

- **ffmpeg:** The free program that does the actual work in the video and audio scripts.
- **Codec:** The method that is used to store video or sound in less space. H.264 plays nearly everywhere. H.265 is smaller, but newer.
- **Encode:** To store video or sound again with a codec. It takes time, and usually costs a little quality.
- **Bitrate:** How much data is used for each second. More means better quality and a bigger file.
- **Dynamic range:** The difference between the quietest and the loudest sound. A small range is easier to hear at low volume.
- **dB, LU and LUFS:** Units for how loud sound is. LUFS measures loudness the way ears hear it, and closer to zero is louder. LU is a difference between two such values.
- **Resolution:** How many pixels a picture has. 1080p means that the shorter side has 1080.
- **Shape (aspect ratio):** Width compared to height. 16:9 is a wide screen, and 9:16 an upright phone.
- **Captions (subtitles):** Text that shows what is said. `.srt` and `.vtt` files hold the text with its times.
- **Waveform:** A drawing of sound, from left to right, that is taller where it is louder.
- **Spectrogram:** A drawing of sound that shows which pitches are heard at which time.
- **Dithering:** Mixing dots of a few colors, so that it looks as if there were more.
- **Seam carving:** Making a picture narrower by cutting out paths where little is to be seen, so that the rest keeps its shape. [carve_images](images/carve_images.md) does it.
- **HDR:** Video with brighter and richer colors than usual, which needs a screen that supports it.
- **Exif:** Details that a camera hides in a photo, such as the date, the camera and often the place.

## Tables

- **CSV:** A table as plain text, with one row on each line and commas between the columns. Every spreadsheet program can open and save it.
- **TSV:** The same with tabs instead of commas.
- **JSON:** A way to write data as text that most programs and websites use to exchange it.
- **JSON Lines:** JSON with one row on each line, which suits very long lists.
- **UTF-8:** The usual way to store text today, with the letters of all languages.

## Programs that talk to each other

- **API:** The way in for other programs. [The web app has one](api.md), so that your own programs can do what its page does.
- **Access token:** A long password for a program. It can be removed without changing the password that people use.
- **OpenAPI:** A file that describes an API so exactly that other programs can read it.
- **Swagger UI:** A page made from such a file, on which you can read about the API and try it.
- **Postman:** A program for trying out APIs by hand.
- **Prometheus:** A program that collects numbers from servers, and can warn you when they look wrong.
- **Log:** A list of what a program did and when.

## Working on the scripts

- **Repository:** The folder with all the files of a project and the history of every change.
- **Pull request:** A proposed change on GitHub, which can be checked before it becomes part of the project.
- **Git:** The program that keeps the history of a repository. `git clone` gets a copy, and `git pull` brings that copy up to date.
- **Docstring:** The description at the top of a function in Python code. The code reference is made from these.
- **Release:** A numbered version of a project, as one file to download.
- **Checksum:** A short code that is calculated from a file. If the code is the same, so is the file.
- **ffprobe:** A part of ffmpeg that tells what is in a file, such as its length and size.
