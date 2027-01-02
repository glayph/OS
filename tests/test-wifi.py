#!/usr/bin/env python3
"""The Wi-Fi page's nmcli parsing and connection logic, without a radio."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop/lib'))
import meowos_network as net  # noqa: E402

assert net.split_terse(r'*:80:WPA2:Cafe\: upstairs') == ['*', '80', 'WPA2', 'Cafe: upstairs']
found = net.parse_networks(' :40:WPA2:Home\n*:70:WPA2:Home\n :90::Open\n :55:WPA2 802.1X:Work\n :99:WPA2:\n')
assert [n['ssid'] for n in found] == ['Home', '(Hidden network)', 'Open', 'Work']
assert found[0]['active'] and found[0]['signal'] == 70 and found[2]['security'] == ''
assert net.is_enterprise(found[3]['security'])


class Fake:
    """Records commands; a new connection fails and leaves a profile behind, as nmcli does."""
    def __init__(self):
        self.calls, self.profiles = [], {}

    def __call__(self, command, timeout=4):
        self.calls.append(command)
        if command[1:4] == ['-t', '-f', 'UUID,TYPE']:
            return 0, '\n'.join(f'{uuid}:802-11-wireless' for uuid in self.profiles), ''
        if command[1:3] == ['-g', '802-11-wireless.ssid']:
            return 0, self.profiles[command[-1]], ''
        if 'connect' in command:
            self.profiles['new-id'] = command[command.index('connect') + 1]
            return 4, '', 'Error: Secrets were required, but not provided.'
        if 'delete' in command:
            self.profiles.pop(command[-1], None)
        return 0, '', ''


fake = Fake()
ok, message = net.connect_wifi('Home', 'wrongpass', run=fake)
assert not ok and message == 'Wrong or missing password.' and fake.profiles == {}
fake = Fake()
fake.profiles = {'abc': 'Home'}
assert net.connect_wifi('Home', profile='abc', run=fake) == (True, '')
assert fake.calls == [['nmcli', '-w', '30', 'connection', 'up', 'uuid', 'abc']]
assert net.wifi_snapshot(run=lambda c, t=4: (0, 'ethernet:connected', ''))['available'] is False
assert net.wifi_snapshot(run=lambda c, t=4: (8, '', 'not running'))['error'] == 'not running'
print('Wi-Fi parsing and connection contracts: PASS')
