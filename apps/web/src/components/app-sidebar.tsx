"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import {
  Activity,
  BadgeCheck,
  Blocks,
  Building2,
  ChevronsUpDown,
  ClipboardCheck,
  Contact,
  Gauge,
  HandCoins,
  Layers,
  LifeBuoy,
  LogOut,
  MessagesSquare,
  Monitor,
  Moon,
  PlugZap,
  Rocket,
  ReceiptIndianRupee,
  ScrollText,
  ShieldCheck,
  Settings2,
  Sun,
  Users,
  Wallet,
  Workflow,
} from "lucide-react";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { BrandMark } from "@/components/brand";

type Business = { tenant_id: string; name: string; roles: string[] };
type NavItem = { href: string; label: string; icon: React.ComponentType<{ className?: string }> };

export const NAV: { label: string; items: NavItem[] }[] = [
  { label: "Workspace", items: [{ href: "/", label: "Overview", icon: Gauge }] },
  {
    label: "Recovery",
    items: [
      { href: "/recovery", label: "Recovery Centre", icon: HandCoins },
      { href: "/services", label: "Services", icon: Layers },
      { href: "/customers", label: "Customers", icon: Contact },
      { href: "/conversations", label: "Conversations", icon: MessagesSquare },
    ],
  },
  {
    label: "Finance",
    items: [
      { href: "/debits", label: "Payments", icon: Wallet },
      { href: "/receivables", label: "Invoices", icon: ReceiptIndianRupee },
      { href: "/settlements", label: "Settlements", icon: BadgeCheck },
      { href: "/reports", label: "Reports", icon: Activity },
    ],
  },
  {
    label: "Control",
    items: [
      { href: "/automations", label: "Automations", icon: Workflow },
      { href: "/approvals", label: "Approvals", icon: ClipboardCheck },
      { href: "/audit", label: "Activity", icon: ScrollText },
      { href: "/compliance", label: "Compliance", icon: ShieldCheck },
    ],
  },
  {
    label: "Management",
    items: [
      { href: "/setup", label: "Integrations", icon: PlugZap },
      { href: "/settings/team", label: "Team", icon: Users },
      { href: "/settings", label: "Settings", icon: Settings2 },
      { href: "/assistant", label: "Help & support", icon: LifeBuoy },
      { href: "/platform", label: "Platform console", icon: Blocks },
    ],
  },
];

function initials(name?: string | null): string {
  return (
    (name ?? "?")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase())
      .join("") || "?"
  );
}

export function AppSidebar({
  user,
  businesses,
  current,
  switchAction,
  demo = false,
  platform = false,
}: {
  user: { name?: string; email?: string } | null;
  businesses: Business[];
  current?: Business;
  switchAction: (formData: FormData) => Promise<void>;
  demo?: boolean;
  platform?: boolean;
}) {
  const pathname = usePathname();
  const { theme, setTheme } = useTheme();
  const isActive = (href: string) =>
    href === "/"
      ? pathname === "/"
      : pathname === href || (href !== "/settings" && pathname.startsWith(href + "/"));
  return (
    <Sidebar collapsible="icon" variant="inset">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <SidebarMenuButton size="lg" className="data-[state=open]:bg-sidebar-accent">
                  <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                    <BrandMark className="size-5" />
                  </div>
                  <div className="grid flex-1 text-left leading-tight">
                    <span className="truncate text-sm font-semibold">{current?.name ?? "Nirantar"}</span>
                    <span className="truncate text-xs text-muted-foreground">
                      {current ? current.roles.join(", ").replaceAll("_", " ") : "Recurring-revenue OS"}
                    </span>
                  </div>
                  {businesses.length > 0 && <ChevronsUpDown className="ml-auto size-4 text-muted-foreground" />}
                </SidebarMenuButton>
              </DropdownMenuTrigger>
              {businesses.length > 0 && (
                <DropdownMenuContent className="min-w-60" align="start" side="bottom">
                  <DropdownMenuLabel className="text-xs text-muted-foreground">Businesses</DropdownMenuLabel>
                  {businesses.map((b) => (
                    <form key={b.tenant_id} action={switchAction}>
                      <input type="hidden" name="tenant_id" value={b.tenant_id} />
                      <input type="hidden" name="return_to" value="/" />
                      <DropdownMenuItem asChild>
                        <button className="w-full cursor-pointer">
                          <Building2 className="size-4" />
                          <span className="truncate">{b.name}</span>
                          {b.tenant_id === current?.tenant_id && (
                            <BadgeCheck className="ml-auto size-4 text-primary" />
                          )}
                        </button>
                      </DropdownMenuItem>
                    </form>
                  ))}
                  <DropdownMenuSeparator />
                  <DropdownMenuItem asChild>
                    <Link href="/onboarding?new=1">
                      <Rocket className="size-4" />
                      Start another business
                    </Link>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              )}
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        {NAV.map((group) => (
          <SidebarGroup key={group.label}>
            <SidebarGroupLabel>{group.label}</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {group.items
                  .filter((item) => platform || item.href !== "/platform")
                  .map((item) => (
                    <SidebarMenuItem key={item.href}>
                      <SidebarMenuButton asChild isActive={isActive(item.href)} tooltip={item.label}>
                        <Link href={item.href}>
                          <item.icon />
                          <span>{item.label}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ))}
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <SidebarMenuButton size="lg" className="data-[state=open]:bg-sidebar-accent">
                  <Avatar className="size-8 rounded-lg">
                    <AvatarFallback className="rounded-lg bg-primary/10 text-xs font-semibold text-primary">
                      {initials(user?.name ?? user?.email)}
                    </AvatarFallback>
                  </Avatar>
                  <div className="grid flex-1 text-left leading-tight">
                    <span className="truncate text-sm font-medium">
                      {user?.name ?? (demo ? "Demo business" : "Local mode")}
                    </span>
                    <span className="truncate text-xs text-muted-foreground">
                      {user?.email ?? (demo ? "Synthetic data · resets on restart" : "No sign-in configured")}
                    </span>
                  </div>
                  <ChevronsUpDown className="ml-auto size-4 text-muted-foreground" />
                </SidebarMenuButton>
              </DropdownMenuTrigger>
              <DropdownMenuContent className="min-w-56" side="top" align="end">
                <DropdownMenuLabel className="text-xs text-muted-foreground">Appearance</DropdownMenuLabel>
                <DropdownMenuRadioGroup value={theme ?? "system"} onValueChange={setTheme}>
                  <DropdownMenuRadioItem value="light">
                    <Sun className="size-4" />
                    Light
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="dark">
                    <Moon className="size-4" />
                    Dark
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="system">
                    <Monitor className="size-4" />
                    System
                  </DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
                {user && (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuGroup>
                      <DropdownMenuItem asChild>
                        <Link href="/settings/team">
                          <Users className="size-4" />
                          Team
                        </Link>
                      </DropdownMenuItem>
                      <DropdownMenuItem asChild>
                        <Link href="/audit">
                          <Activity className="size-4" />
                          Activity
                        </Link>
                      </DropdownMenuItem>
                    </DropdownMenuGroup>
                    <DropdownMenuSeparator />
                    <form action="/auth/logout" method="post">
                      <DropdownMenuItem asChild>
                        <button className="w-full cursor-pointer">
                          <LogOut className="size-4" />
                          Sign out
                        </button>
                      </DropdownMenuItem>
                    </form>
                  </>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
