'use client'

import { useState } from 'react'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { createClient } from '@/lib/supabaseClient'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { LayoutDashboard, Flame, LogOut, Menu } from 'lucide-react'

export function Sidebar() {
  const [isOpen, setIsOpen] = useState(true)
  const pathname = usePathname()
  const router = useRouter()
  const [supabase] = useState(() => createClient())

  const handleLogout = async () => {
    await supabase.auth.signOut()
    router.push('/login')
    router.refresh()
  }

  const toggleSidebar = () => setIsOpen(!isOpen)

  const navItems = [
    { name: 'Hot On-Chain', href: '/dashboard/hot-on-chain', icon: Flame },
    { name: 'Database', href: '/dashboard/database', icon: LayoutDashboard },
  ]

  return (
    <div className={cn(
      "flex flex-col h-screen bg-white border-r transition-all duration-300",
      isOpen ? "w-64" : "w-20"
    )}>
      <div className="flex items-center justify-between p-4 border-b h-16">
        {isOpen && <h1 className="text-xl font-bold text-gray-900 truncate">Turbomarkets</h1>}
        <Button variant="ghost" size="icon" onClick={toggleSidebar} className={cn(!isOpen && "mx-auto")} aria-label={isOpen ? "Collapse sidebar" : "Expand sidebar"}>
          <Menu className="h-5 w-5" />
        </Button>
      </div>

      <nav className="flex-1 p-4 space-y-2">
        {navItems.map((item) => (
          <Link key={item.href} href={item.href} aria-label={item.name}>
            <span className={cn(
              "flex items-center gap-3 px-3 py-2 rounded-md transition-colors",
              pathname.startsWith(item.href)
                ? "bg-gray-100 text-gray-900 font-medium"
                : "text-gray-500 hover:text-gray-900 hover:bg-gray-50",
              !isOpen && "justify-center px-2"
            )}>
              <item.icon className="h-5 w-5 shrink-0" />
              {isOpen && <span>{item.name}</span>}
            </span>
          </Link>
        ))}
      </nav>

      <div className="p-4 border-t">
        <Button 
          variant="ghost" 
          className={cn("w-full justify-start text-red-600 hover:text-red-700 hover:bg-red-50", !isOpen && "justify-center px-0")}
          onClick={handleLogout}
        >
          <LogOut className="h-5 w-5 shrink-0" />
          {isOpen && <span className="ml-2">Logout</span>}
        </Button>
      </div>
    </div>
  )
}
