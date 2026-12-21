cd "$(mktemp -d)"
try() { n=$1; shift; ffmpeg -nostdin -v error -y -f lavfi -i testsrc2=s=160x120:r=25:d=20 "$@" -c:v libx264 -c:a pcm_s16le $n.mkv; echo "TRY $n"; ffprobe -v error -select_streams a -show_entries packet=pts_time -of csv=p=0 $n.mkv | awk -F, 'NR>1&&$1-p>0.2{print "GAP",p,$1}{p=$1}END{print "PACKETS",NR,"LAST",p}'; ffmpeg -hide_banner -nostdin -i $n.mkv -vn -af aresample=async=1:first_pts=0,silencedetect=d=0.5 -f null - 2>&1 | grep -o 'silence_.*' ; }
S="-f lavfi -i sine=440:d=20"; S16="-f lavfi -i sine=440:d=16"
try sel_af $S -af "aselect='not(between(mod(t,8),3,5))'"
try sel_simple $S -af "aselect='lt(t,3)+gt(t,5)'"
try sel_none $S -af "aselect='lt(t,3)'"
try sel_n $S -af "aselect='lt(n,130)+gt(n,215)'"
try setpts $S16 -af "asetpts='PTS+2/TB*gte(PTS*TB,3)+2/TB*gte(PTS*TB,9)'"
try setpts_n $S16 -af "asetpts='N/SR/TB+2/TB*gte(N/SR,3)+2/TB*gte(N/SR,9)'"
ffmpeg -nostdin -v error -f lavfi -i sine=440:d=0.1 -af "aselect='lt(t,3)',ashowinfo" -f null - 2>&1 | head -3
ffmpeg -nostdin -hide_banner -f lavfi -i sine=440:d=6 -af "aselect='lt(t,3)',ashowinfo" -f null - 2>&1 | grep ashowinfo | sed -n '1p;$p' | cut -c1-160
