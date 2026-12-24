/**
 * Pocket Studio TW nearby Wi-Fi picker (station setup).
 *
 * Lists the networks this PC can see (`station_wifi_scan` in the desktop
 * backend) so the operator taps the home network instead of typing its
 * name; only the password is typed. The manual name field stays below as
 * the hidden-SSID fallback. Desktop only: outside Tauri (phone, browser,
 * tests) it renders nothing.
 *
 * Station decision: the PC's current Wi-Fi wins. A saved network the
 * scan did not see is marked 目前不在範圍 and is never auto-selected --
 * a stale saved selection is replaced by the PC's current network (or
 * cleared when this PC is not on Wi-Fi), unless the operator picked or
 * typed a network themselves. Saved rows can be forgotten (Windows
 * profile + this app's saved records for that SSID) after a zh-TW
 * confirmation; the current network and camera access points cannot.
 */
import { Wifi01Icon } from '@hugeicons/core-free-icons';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { joinsByItself, useDesktopHomeWifi } from '@/camera/desktop/homeWifi';
import { invoke, isTauri } from '@/camera/desktop/tauri';
import { Spinner } from '@/components/spinner';
import { fonts, spacing, type ThemeColors, useTheme, useThemedStyles } from '@/constants/theme';
import { ConfirmDialog } from './components/Dialogs';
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
  /** Seen in the scan; false = 目前不在範圍; null = scan blocked, unknown. */
  inRange: boolean | null;
  /** This app's kept home Wi-Fi or saved station network. */
  appSaved: boolean;
  /** Scan reported WPA/WEP (true) or an open network (false), when known. */
  secured: boolean | null;
}

interface WifiPickerData {
  networks: NearbyNetwork[];
  /** "permission" | "noAdapter" | "other" | null */
  scanError: string | null;
}

interface ForgottenNetwork {
  forgotAppHome: boolean;
  forgotSavedStation: boolean;
  forgotWindowsProfile: boolean;
}

function detailOf(network: NearbyNetwork): string | undefined {
  const parts: string[] = [];
  if (network.current) parts.push('電腦目前連線中');
  else if (network.source === 'saved') {
    parts.push(network.appSaved ? '本程式已儲存' : '已儲存');
    if (network.inRange === false) parts.push('目前不在範圍');
  }
  if (network.band) parts.push(network.band);
  if (network.signal != null) parts.push(`訊號 ${network.signal}%`);
  if (network.secured === false) parts.push('開放網路');
  return parts.length ? parts.join(' · ') : undefined;
}

function scanErrorText(kind: string | null): string {
  if (kind === 'noAdapter') return '這台電腦找不到無線網路介面卡，請確認 Wi-Fi 已開啟。';
  if (kind === 'other') return '附近 Wi-Fi 掃描失敗（原因已寫入記錄）。';
  return '附近 Wi-Fi 被 Windows 位置權限擋住，只看得到目前連線的網路，也無法判斷已儲存的 Wi-Fi 是否在範圍內。請開啟「位置服務」與「允許桌面應用程式存取你的位置」，再重開程式（程式換資料夾後要重新允許）。';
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
  const home = useDesktopHomeWifi((s) => s.home);
  const refreshHome = useDesktopHomeWifi((s) => s.refresh);
  const [networks, setNetworks] = useState<NearbyNetwork[] | null>(null);
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState<string | null>(null);
  const [autoNote, setAutoNote] = useState<string | null>(null);
  const [forgetTarget, setForgetTarget] = useState<NearbyNetwork | null>(null);
  const [forgetting, setForgetting] = useState(false);
  const [forgetNote, setForgetNote] = useState<{ text: string; error: boolean } | null>(null);

  // Latest props for the scan callback, plus selection provenance: a
  // network the operator tapped or typed is never overridden by a scan,
  // while an auto/prefilled stale saved selection is replaced/cleared.
  const selectedRef = useRef(selectedSsid);
  selectedRef.current = selectedSsid;
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const manualRef = useRef(false);
  const autoRef = useRef<string | null>(null);
  const prevSelectedRef = useRef(selectedSsid);
  useEffect(() => {
    if (selectedSsid !== prevSelectedRef.current && selectedSsid !== autoRef.current) {
      manualRef.current = true;
    }
    prevSelectedRef.current = selectedSsid;
  }, [selectedSsid]);

  const autoSelect = useCallback((ssid: string, note: string) => {
    autoRef.current = ssid;
    manualRef.current = false;
    setAutoNote(note);
    onSelectRef.current(ssid);
  }, []);

  const scan = useCallback(() => {
    if (!isTauri()) return;
    setScanning(true);
    invoke<WifiPickerData>('station_wifi_scan')
      .then((data) => {
        const found = Array.isArray(data?.networks) ? data.networks : [];
        setNetworks(found);
        setScanError(data?.scanError ?? null);
        if (manualRef.current) return;
        const current = found.find((n) => n.current);
        const selected = selectedRef.current;
        const selectedNet = found.find((n) => n.ssid === selected);
        const staleSaved =
          !!selected && selectedNet?.source === 'saved' && selectedNet.inRange === false;
        // Scan blocked (inRange unknown) still prefers the known current
        // network for an auto selection; only the 目前不在範圍 label and
        // clearing wait for a scan that actually ran.
        const savedNotSeen =
          !!selected && selectedNet?.source === 'saved' && selectedNet.inRange !== true;
        const selectedMissing = !!selected && !selectedNet && !data?.scanError;
        if (current && selected !== current.ssid && (!selected || savedNotSeen || selectedMissing)) {
          autoSelect(
            current.ssid,
            staleSaved
              ? `已儲存的 Wi-Fi 目前不在範圍，已自動改用電腦目前連線的 Wi-Fi「${current.ssid}」。`
              : selected
                ? `已自動改用電腦目前連線的 Wi-Fi「${current.ssid}」。`
                : `已自動選擇電腦目前連線的 Wi-Fi「${current.ssid}」。`,
          );
        } else if (!current && (staleSaved || selectedMissing)) {
          autoSelect('', '已儲存的 Wi-Fi 目前不在範圍，已清除自動選擇，請選擇附近的 Wi-Fi。');
        }
      })
      .catch(() => {
        setNetworks([]);
        setScanError('other');
      })
      .finally(() => setScanning(false));
  }, [autoSelect]);

  useEffect(() => {
    scan();
  }, [scan]);

  if (!isTauri()) return null;

  const current = (networks ?? []).filter((n) => n.source === 'current');
  const saved = (networks ?? []).filter((n) => n.source === 'saved');
  const nearby = (networks ?? []).filter((n) => n.source === 'nearby');
  const selectedNet = (networks ?? []).find((n) => n.ssid === selectedSsid);
  const passwordPrompt =
    selectedNet?.current && !joinsByItself(home, selectedNet.ssid)
      ? selectedNet.secured === false
        ? null
        : '這是電腦目前連線的 Wi-Fi，沒有已儲存的密碼可用，請在下方輸入這個 Wi-Fi 的密碼（不會使用舊的已儲存密碼；開放網路才可留空）。'
      : null;

  const forget = async (target: NearbyNetwork) => {
    setForgetting(true);
    setForgetNote(null);
    try {
      await invoke<ForgottenNetwork>('station_forget_network', { ssid: target.ssid });
      setNetworks((list) => (list ?? []).filter((n) => n.ssid !== target.ssid));
      if (selectedRef.current === target.ssid) {
        const fallback = (networks ?? []).find((n) => n.current && n.ssid !== target.ssid);
        autoSelect(
          fallback?.ssid ?? '',
          fallback
            ? `已忘記「${target.ssid}」，已改用電腦目前連線的 Wi-Fi「${fallback.ssid}」。`
            : `已忘記「${target.ssid}」，請重新選擇 Wi-Fi。`,
        );
      }
      setForgetNote({ text: `已忘記「${target.ssid}」。`, error: false });
      void refreshHome();
    } catch (error) {
      setForgetNote({
        text: typeof error === 'string' ? error : '忘記失敗，請再試一次。',
        error: true,
      });
    } finally {
      setForgetting(false);
      setForgetTarget(null);
    }
  };

  const row = (network: NearbyNetwork, last: boolean) => (
    <ChoiceRow
      key={network.ssid}
      testID={`setup.wifi.${network.ssid}`}
      accessibilityLabel={`選擇 ${network.ssid}`}
      icon={Wifi01Icon}
      title={network.ssid}
      subtitle={detailOf(network)}
      selected={
        network.ssid === selectedSsid &&
        !(network.source === 'saved' && network.inRange === false && !manualRef.current)
      }
      onPress={() => {
        manualRef.current = true;
        setAutoNote(null);
        onSelect(network.ssid);
      }}
      last={last}
    />
  );
  const section = (label: string, list: NearbyNetwork[]) =>
    list.length ? (
      <ListGroup label={label}>{list.map((n, i) => row(n, i === list.length - 1))}</ListGroup>
    ) : null;
  const savedSection = saved.length ? (
    <ListGroup label="已儲存的 Wi-Fi">
      {saved.map((network, i) => (
        <View key={network.ssid}>
          {row(network, false)}
          <Pressable
            testID={`setup.wifi.forget.${network.ssid}`}
            accessibilityRole="button"
            accessibilityLabel={`忘記 ${network.ssid}`}
            disabled={forgetting}
            onPress={() => setForgetTarget(network)}
            style={({ pressed }) => [
              styles.forgetRow,
              i < saved.length - 1 && styles.forgetRowBorder,
              pressed && styles.pressed,
            ]}
          >
            <Text style={styles.forgetText}>忘記這個網路</Text>
          </Pressable>
        </View>
      ))}
    </ListGroup>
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
          {savedSection}
          {section('附近的 Wi-Fi', nearby)}
          {autoNote ? <Text style={styles.noteText}>{autoNote}</Text> : null}
          {passwordPrompt ? <Text style={styles.noteText}>{passwordPrompt}</Text> : null}
          {forgetNote ? (
            <Text style={[styles.noteText, forgetNote.error && { color: colors.destructive }]}>
              {forgetNote.text}
            </Text>
          ) : null}
          {scanError ? (
            <>
              <Text style={styles.noteText}>
                {scanErrorText(scanError)}
                {current.length || saved.length
                  ? '上面目前連線與已儲存的清單照樣可以點選，不受影響。'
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
      <ConfirmDialog
        visible={!!forgetTarget}
        title="忘記這個 Wi-Fi？"
        message={`將忘記「${forgetTarget?.ssid ?? ''}」：移除 Windows 已儲存的 Wi-Fi 設定檔（下次連它要重新輸入密碼），以及本程式為這個網路儲存的家用 Wi-Fi／相機站台記錄（下次要用它連相機需重新設定）。相機本身的設定不會改變，電腦也不會加入相機的 Wi-Fi。`}
        confirmTitle={forgetting ? '忘記中…' : '忘記'}
        destructive
        onCancel={() => {
          if (!forgetting) setForgetTarget(null);
        }}
        onConfirm={() => {
          if (forgetTarget && !forgetting) void forget(forgetTarget);
        }}
      />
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
    forgetRow: {
      alignItems: 'flex-end' as const,
      paddingHorizontal: 16,
      paddingVertical: 8,
    },
    forgetRowBorder: {
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.border,
    },
    forgetText: { fontFamily: fonts.semibold, fontSize: 13, color: colors.destructive },
    rescan: { alignSelf: 'flex-start' as const, paddingHorizontal: 4, paddingVertical: 2 },
    rescanText: { fontFamily: fonts.semibold, fontSize: 14, color: colors.primary },
    rescanDisabled: { color: colors.mutedForeground },
    pressed: { opacity: 0.75 },
  };
}
