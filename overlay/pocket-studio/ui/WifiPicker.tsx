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
  /** "current" | "saved" | "nearby" */
  source: string;
  current: boolean;
}

interface WifiPickerData {
  networks: NearbyNetwork[];
  /** "permission" | "noAdapter" | "other" | null */
  scanError: string | null;
}

function detailOf(network: NearbyNetwork): string | undefined {
  const parts: string[] = [];
  if (network.current) parts.push('電腦目前連線中');
  else if (network.source === 'saved') parts.push('已儲存');
  if (network.band) parts.push(network.band);
  if (network.signal != null) parts.push(`訊號 ${network.signal}%`);
  return parts.length ? parts.join(' · ') : undefined;
}

function scanErrorText(kind: string | null): string {
  if (kind === 'noAdapter') return '這台電腦找不到無線網路介面卡，請確認 Wi-Fi 已開啟。';
  if (kind === 'other') return '附近 Wi-Fi 掃描失敗（原因已寫入記錄）。';
  return '附近 Wi-Fi 被 Windows 位置權限擋住，只看得到目前連線的網路。請開啟「位置服務」與「允許桌面應用程式存取你的位置」，再重開程式（程式換資料夾後要重新允許）。';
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
  const [scanError, setScanError] = useState<string | null>(null);

  const scan = useCallback(() => {
    if (!isTauri()) return;
    setScanning(true);
    invoke<WifiPickerData>('station_wifi_scan')
      .then((data) => {
        const found = Array.isArray(data?.networks) ? data.networks : [];
        setNetworks(found);
        setScanError(data?.scanError ?? null);
        // The network this PC is on is almost always the right choice.
        const current = found.find((n) => n.current);
        if (current && !selectedSsid) onSelect(current.ssid);
      })
      .catch(() => {
        setNetworks([]);
        setScanError('other');
      })
      .finally(() => setScanning(false));
    // selectedSsid/onSelect read once per scan press, not a rescan trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    scan();
  }, [scan]);

  if (!isTauri()) return null;

  const current = (networks ?? []).filter((n) => n.source === 'current');
  const saved = (networks ?? []).filter((n) => n.source === 'saved');
  const nearby = (networks ?? []).filter((n) => n.source === 'nearby');
  const row = (network: NearbyNetwork, last: boolean) => (
    <ChoiceRow
      key={network.ssid}
      testID={`setup.wifi.${network.ssid}`}
      accessibilityLabel={`選擇 ${network.ssid}`}
      icon={Wifi01Icon}
      title={network.ssid}
      subtitle={detailOf(network)}
      selected={network.ssid === selectedSsid}
      onPress={() => onSelect(network.ssid)}
      last={last}
    />
  );
  const section = (label: string, list: NearbyNetwork[]) =>
    list.length ? (
      <ListGroup label={label}>{list.map((n, i) => row(n, i === list.length - 1))}</ListGroup>
    ) : null;

  return (
    <View style={styles.stack}>
      {networks === null || scanning ? (
        <ListGroup label="選擇 Wi-Fi（點選即可，不必打名稱）">
          <View style={styles.statusRow}>
            <Spinner size={16} opacity={1} color={colors.mutedForeground} />
            <Text style={styles.statusText}>正在讀取 Wi-Fi 清單…</Text>
          </View>
        </ListGroup>
      ) : (
        <>
          {section('電腦目前連線的 Wi-Fi', current)}
          {section('已儲存的 Wi-Fi', saved)}
          {section('附近的 Wi-Fi', nearby)}
          {scanError ? (
            <>
              <Text style={styles.noteText}>
                {scanErrorText(scanError)}
                {current.length || saved.length
                  ? '上面已儲存的清單照樣可以點選，不受影響。'
                  : '也可以直接在下方手動輸入名稱。'}
              </Text>
              {scanError === 'permission' ? (
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="開啟 Windows 位置設定"
                  onPress={() => invoke('station_open_location_settings').catch(() => {})}
                  style={({ pressed }) => [styles.rescan, pressed && styles.pressed]}
                >
                  <Text style={styles.rescanText}>開啟位置設定</Text>
                </Pressable>
              ) : null}
            </>
          ) : null}
          {!networks.length && !scanError ? (
            <Text style={styles.noteText}>沒有可選的 Wi-Fi，請在下方手動輸入名稱。</Text>
          ) : null}
        </>
      )}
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
    noteText: { fontFamily: fonts.regular, fontSize: 13, color: colors.mutedForeground, paddingHorizontal: 4 },
    rescan: { alignSelf: 'flex-start' as const, paddingHorizontal: 4, paddingVertical: 2 },
    rescanText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.primary },
    rescanDisabled: { color: colors.mutedForeground },
    pressed: { opacity: 0.75 },
  };
}
