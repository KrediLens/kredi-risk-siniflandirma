"use client";

import { usePathname } from "next/navigation";
import type { NavItem } from "@/lib/nav";
import NavList from "./NavList";

export default function NavLinks({ items }: { items: NavItem[] }) {
  return <NavList items={items} pathname={usePathname()} />;
}
