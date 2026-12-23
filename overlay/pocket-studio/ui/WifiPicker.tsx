/**
 * Pocket Studio TW nearby Wi-Fi picker (station setup).
 *
 * Lists the networks this PC can see (`station_wifi_scan` in the desktop
 * backend, Windows `netsh wlan show networks mode=bssid`) so the operator
 * taps the home network instead of typing its name; only the password is
 * typed. The manual name field stays below as the hidden-SSID fallback.
 * Desktop only: outside Tauri (phone, browser, tests) it renders nothing.
 */
import { Wifi01Icon } from '@hugeicons/core-free-icons';
import { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { invoke, isTauri } from '@/camera/desktop/tauri';
import { Icon } from '@/components/icon';
import { Spinner } from '@/components/spinner';
import { fonts, spacing, type ThemeColors, useTheme, useThemedStyles } from '@/constants/theme';
import { ChoiceRow, ListGroup } from './components/PairPieces';

export interface NearbyNetwork {
  ssid: string;
  /** 0-100, when the scan reported it. */
  signal: number | null;
  channel: number | null;
  /** "2.4 GHz" / "5 GHz" / "6 GHz" from the channel, when known. */
  band: string | null;
}

function detailOf(network: NearbyNetwork): string | undefined {
  const parts: string[] = [];
  if (network.band) parts.push(network.band);
  if (network.signal != null) parts.push(`訊號 ${network.signal}%`);
  return parts.length ? parts.join(' · ') : undefined;
}

export function WifiPicker({
  selectedSsid,
  onSelect,
}: {
  selectedSsid: string;
  onSelect: (ssid: string) => void;
}) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const [networks, setNetworks] = useState<NearbyNetwork[] | null>(null);
  const [scanning, setScanning] = useState(false);
  const [failed, setFailed] = useState(false);

  const scan = useCallback(() => {
    if (!isTauri()) return;
    setScanning(true);
    setFailed(false);
    invoke<NearbyNetwork[]>('station_wifi_scan')
      .then((found) => setNetworks(Array.isArray(found) ? found : []))
      .catch(() => {
        setNetworks([]);
        setFailed(true);
      })
      .finally(() => setScanning(false));
  }, []);

  useEffect(() => {
    scan();
  }, [scan]);

  if (!isTauri()) return null;

  return (
    <View style={styles.stack}>
      <ListGroup label="附近的 Wi-Fi（點選即可，不必打名稱）">
        {networks === null || scanning ? (
          <View style={styles.statusRow}>
            <Spinner size={16} opacity={1} color={colors.mutedForeground} />
            <Text style={styles.statusText}>正在掃描附近的 Wi-Fi…</Text>
          </View>
        ) : networks.length ? (
          networks.map((network, i) => (
            <ChoiceRow
              key={network.ssid}
              testID={`setup.wifi.${network.ssid}`}
              accessibilityLabel={`選擇 ${network.ssid}`}
              icon={Wifi01Icon}
              title={network.ssid}
              subtitle={detailOf(network)}
              selected={network.ssid === selectedSsid}
              onPress={() => onSelect(network.ssid)}
              last={i === networks.length - 1}
            />
          ))
        ) : (
          <View style={styles.statusRow}>
            <Icon icon={Wifi01Icon} size={16} color={colors.mutedForeground} />
            <Text style={styles.statusText}>
              {failed
                ? '掃描失敗。Windows 掃描附近 Wi-Fi 需要位置權限：請到「設定 → 隱私權與安全性 → 位置」開啟「位置服務」與「允許桌面應用程式存取你的位置」，再按重新掃描。也可以直接在下方手動輸入名稱。'
                : '沒有掃到 Wi-Fi。若附近明明有網路，多半是 Windows 位置權限未開：「設定 → 隱私權與安全性 → 位置」開啟「位置服務」與「允許桌面應用程式存取你的位置」，再按重新掃描。也可以直接在下方手動輸入名稱。'}
            </Text>
          </View>
        )}
      </ListGroup>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="重新掃描附近的 Wi-Fi"
        disabled={scanning}
        onPress={scan}
        style={({ pressed }) => [styles.rescan, pressed && styles.pressed]}
      >
        <Text style={[styles.rescanText, scanning && styles.rescanDisabled]}>重新掃描</Text>
      </Pressable>
    </View>
  );
}

function createStyles(colors: ThemeColors) {
  return {
    stack: { gap: spacing.sm },
    statusRow: {
      flexDirection: 'row' as const,
      alignItems: 'center' as const,
      gap: spacing.sm,
      paddingHorizontal: 16,
      paddingVertical: 14,
    },
    statusText: { fontFamily: fonts.regular, fontSize: 14, color: colors.mutedForeground },
    rescan: { alignSelf: 'flex-start' as const, paddingHorizontal: 4, paddingVertical: 2 },
    rescanText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.primary },
    rescanDisabled: { color: colors.mutedForeground },
    pressed: { opacity: 0.75 },
  };
}
