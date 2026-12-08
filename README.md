# Huawei E3372 on Arch Linux

This setup brings the modem online after you plug it in.

## How it works

1. The kernel binds the modem to the `option` and `huawei_cdc_ncm` drivers.
2. `/dev/ttyUSB1` serves as the AT control port.
3. `huawei-connect` sends `AT^NDISDUP=1,1,"free"` on that port. The APN comes from the SIM profile.
4. `systemd-networkd` gets an IPv4 address through DHCP on `wwp0s20f0u2i2`.
5. A udev rule starts `huawei-connect.service` when the NCM interface appears.

## Installed files

- `huawei-connect.py` goes to `/usr/local/bin/huawei-connect`.
- `huawei-connect.service` goes to `/etc/systemd/system/`.
- `99-huawei-connect.rules` goes to `/etc/udev/rules.d/`.

## Check the connection

Plug in the modem. Wait about 10 seconds. Then run:

```sh
networkctl status wwp0s20f0u2i2
ping -I wwp0s20f0u2i2 -c 3 1.1.1.1
```

## Change the APN

Edit `Environment=HUAWEI_APN=...` in `/etc/systemd/system/huawei-connect.service`. Then run:

```sh
sudo systemctl daemon-reload
sudo systemctl start huawei-connect.service
```
