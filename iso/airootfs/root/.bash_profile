# Start the installer on the first console only.
if [[ $(tty) == /dev/tty1 || $(tty) == /dev/ttyS0 ]]; then
    glayphos-install --from-boot
fi
