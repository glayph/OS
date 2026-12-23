# Start the installer on the first console only.
if [[ $(tty) == /dev/tty1 || $(tty) == /dev/ttyS0 ]]; then
    customos-install --from-boot
fi
