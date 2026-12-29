import { HugeiconsIcon } from "@hugeicons/react";
import {
  AiChat02Icon,
  Cancel01Icon,
  ArrowLeft01Icon,
  ArrowRight02Icon,
  PlayIcon,
  PauseIcon,
  PreviousIcon,
  NextIcon,
  ArrowReloadHorizontalIcon,
  Home01Icon,
  ChartAnalysisIcon,
  PieChart02Icon,
  Wallet02Icon,
  WorkflowCircle01Icon,
  EyeIcon,
  EyeOffIcon,
  Calendar03Icon,
  ArrowDown01Icon,
  ArrowRight01Icon,
  Settings04Icon,
  Chart01Icon,
  BankIcon,
  SidebarLeft01Icon,
  CommandIcon,
  ShieldCheckIcon,
  Clock01Icon,
  PlayCircleIcon,
  DashboardSquare01Icon,
  Target02Icon,
  TestTube01Icon,
  MicroscopeIcon,
  ScanLineIcon,
  LockIcon,
  File02Icon,
  GitBranchIcon,
  ScaleIcon,
  CheckmarkCircle01Icon,
  LockKeyholeIcon,
  CircleIcon,
  Chart03Icon,
  Grid2X2Icon,
  ArrowUpRight01Icon,
  ArrowDownRight01Icon,
} from "@hugeicons/core-free-icons";

function glyph(icon: typeof EyeIcon) {
  return function Glyph({
    size = 17,
    strokeWidth = 1.65,
    color,
    className,
  }: {
    size?: number;
    strokeWidth?: number;
    color?: string;
    className?: string;
  }) {
    return (
      <HugeiconsIcon
        icon={icon}
        color={color}
        size={size}
        strokeWidth={strokeWidth}
        className={className}
        aria-hidden="true"
      />
    );
  };
}
export const ChartNoAxesCombined = glyph(ChartAnalysisIcon);
export const ChartPie = glyph(PieChart02Icon);
export const Wallet = glyph(Wallet02Icon);
export const Workflow = glyph(WorkflowCircle01Icon);
export const Eye = glyph(EyeIcon);
export const EyeOff = glyph(EyeOffIcon);
export const CalendarDays = glyph(Calendar03Icon);
export const ChevronDown = glyph(ArrowDown01Icon);
export const ChevronRight = glyph(ArrowRight01Icon);
export const SlidersHorizontal = glyph(Settings04Icon);
export const ChartColumn = glyph(Chart01Icon);
export const Landmark = glyph(BankIcon);
export const PanelLeft = glyph(SidebarLeft01Icon);
export const Command = glyph(CommandIcon);
export const ShieldCheck = glyph(ShieldCheckIcon);
export const History = glyph(Clock01Icon);
export const PlayCircle = glyph(PlayCircleIcon);
export const LayoutGrid = glyph(DashboardSquare01Icon);
export const Target = glyph(Target02Icon);
export const FlaskConical = glyph(TestTube01Icon);
export const Microscope = glyph(MicroscopeIcon);
export const ScanLine = glyph(ScanLineIcon);
export const Lock = glyph(LockIcon);
export const FileText = glyph(File02Icon);
export const GitBranch = glyph(GitBranchIcon);
export const Scale = glyph(ScaleIcon);
export const CircleCheck = glyph(CheckmarkCircle01Icon);
export const LockKeyhole = glyph(LockKeyholeIcon);
export const CircleDashed = glyph(CircleIcon);
export const ChartNoAxesColumn = glyph(Chart03Icon);
export const Grid2X2 = glyph(Grid2X2Icon);
export const ArrowUpRight = glyph(ArrowUpRight01Icon);
export const ArrowDownRight = glyph(ArrowDownRight01Icon);
export const Home = glyph(Home01Icon);

export const Assistant = glyph(AiChat02Icon);
export const Close = glyph(Cancel01Icon);
export const ChevronLeft = glyph(ArrowLeft01Icon);
export const GoArrow = glyph(ArrowRight02Icon);
export const Play = glyph(PlayIcon);
export const Pause = glyph(PauseIcon);
export const First = glyph(PreviousIcon);
export const Last = glyph(NextIcon);
export const Restart = glyph(ArrowReloadHorizontalIcon);
