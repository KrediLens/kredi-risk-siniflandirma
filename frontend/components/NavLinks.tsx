"use client";

import { usePathname } from "next/navigation";
import type { NavSection } from "@/lib/nav";
import NavList from "./NavList";

export default function NavLinks({ sections }: { sections: NavSection[] }) {
  return <NavList sections={sections} pathname={usePathname()} />;
}
