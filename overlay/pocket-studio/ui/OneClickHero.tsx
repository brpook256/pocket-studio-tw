/**
 * Pocket Studio TW one-click connect hero (phase 2 increment).
 *
 * One big button on the home screen, station-first: the camera joins the
 * operator's Wi-Fi (home router or this PC's hotspot) and this PC finds it
 * on that network automatically, so the operator never types an IP address
 * and this PC never joins the camera's own Wi-Fi. The caller only passes a
 * saved station/hotspot camera; with none saved the button leads to first
 * setup instead. Layout logic follows the Mimo-style home card;
 * iconography and colours are our own.
 */
import { Camera01Icon, Wifi01Icon } from '@hugeicons/core-free-icons';
import { Pressable, Text, View } from 'react-native';
import { Icon } from '@/components/icon';
import { Spinner } from '@/components/spinner';
import { fonts, radius, spacing, type ThemeColors, useTheme, useThemedStyles } from '@/constants/theme';

export interface OneClickHeroProps {
  /** Display name of the most recently used saved camera, if any. */
  cameraName?: string;
  /** The operator network that camera joined (home Wi-Fi or PC hotspot), if known. */
  networkName?: string;
  /** That camera is live right now: the button opens the monitor. */
  live: boolean;
  /** A connection is already in flight. */
  busy: boolean;
  /** Immediate zh-TW prompt (saved network not here / password needed). */
  warning?: string;
  onPress: () => void;
}

export function OneClickHero({ cameraName, networkName, live, busy, warning, onPress }: OneClickHeroProps) {
  const { colors } = useTheme();
  const styles = useThemedStyles(createStyles);
  const hasSaved = !!cameraName;
  const title = hasSaved ? cameraName : '連接你的相機';
  const detail = warning && !live
    ? warning
    : live
    ? '已連線，正在監看'
    : hasSaved
      ? `已登記相機${networkName ? ` · ${networkName}` : ''}：先直接連線，找不到才用藍牙喚醒`
      : '第一次先讓相機連上家用 Wi-Fi 或電腦熱點登記，之後按一下直接連線';
  const action = busy ? '連線中…' : live ? '開啟監看' : warning ? '輸入密碼' : hasSaved ? '連線' : '配對相機';

  return (
    <View style={styles.card}>
      <View style={styles.iconChip}>
        <Icon icon={Camera01Icon} size={30} color={colors.inkForeground} />
      </View>
      <View style={styles.text}>
        <Text numberOfLines={1} style={styles.title}>
          {title}
        </Text>
        <Text numberOfLines={2} style={styles.detail}>
          {detail}
        </Text>
        <View style={styles.steps}>
          <Icon icon={Wifi01Icon} size={13} color={colors.mutedForeground} />
          <Text numberOfLines={1} style={styles.stepsText}>
            已登記相機 → 直接連線 → 開啟監看（找不到才藍牙喚醒）
          </Text>
        </View>
      </View>
      <Pressable
        testID="cameras.one-click"
        accessibilityRole="button"
        accessibilityLabel={action}
        accessibilityState={{ disabled: busy }}
        disabled={busy}
        onPress={onPress}
        style={({ pressed }) => [styles.action, busy && styles.disabled, pressed && styles.pressed]}
      >
        {busy ? <Spinner size={16} opacity={1} color={colors.inkForeground} /> : null}
        <Text style={styles.actionText}>{action}</Text>
      </Pressable>
    </View>
  );
}

function createStyles(colors: ThemeColors) {
  return {
    card: {
      flexDirection: 'row' as const,
      alignItems: 'center' as const,
      gap: spacing.md,
      padding: spacing.lg,
      minHeight: 112,
      borderRadius: radius.lg,
      backgroundColor: colors.ink,
    },
    iconChip: {
      width: 60,
      height: 60,
      borderRadius: 18,
      alignItems: 'center' as const,
      justifyContent: 'center' as const,
      backgroundColor: colors.primary,
    },
    text: { flex: 1, minWidth: 0, gap: 4 },
    title: { fontFamily: fonts.semibold, fontSize: 20, color: colors.inkForeground },
    detail: { fontFamily: fonts.regular, fontSize: 13, lineHeight: 18, color: colors.mutedForeground },
    steps: { flexDirection: 'row' as const, alignItems: 'center' as const, gap: 5, marginTop: 2 },
    stepsText: { fontFamily: fonts.regular, fontSize: 12, color: colors.mutedForeground },
    action: {
      flexDirection: 'row' as const,
      alignItems: 'center' as const,
      justifyContent: 'center' as const,
      gap: 8,
      minWidth: 132,
      minHeight: 52,
      paddingHorizontal: 22,
      borderRadius: radius.pill,
      backgroundColor: colors.primary,
    },
    actionText: { fontFamily: fonts.semibold, fontSize: 16, color: colors.inkForeground },
    pressed: { opacity: 0.8 },
    disabled: { opacity: 0.55 },
  };
}
