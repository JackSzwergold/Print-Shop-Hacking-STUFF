# Print Shop Hacking STUFF

A repo for some Print Shop related hacking stuff. Mainly focused on Atari 8-bit stuff.

 - `atr_ps_extract.py`: Code created by the AtariAge user called [16kRAM](https://forums.atariage.com/topic/324752-print-shop-atari-related-graphics/#findComment-5670052). Modified by me to convert file names with forward slashes (`/`) in them to simple dashes (`-`) to make it macOS friendly.
 - `atr_ps_extract.sh`: A Bash shell script I created the make batch conversions of Atari disk images easier to manage.

To use `atr_ps_extract.py` you must install the “Pillow” library for Python via Homebrew like this:

```
brew install Pillow
```