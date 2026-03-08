'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { ExternalLink, TrendingUp, AlertTriangle, ShieldAlert } from "lucide-react"
import { cn } from '@/lib/utils'
import { HotToken } from '@/types'

interface HotTokenCardProps {
  token: HotToken
}

export function HotTokenCard({ token }: HotTokenCardProps) {
  const [timeSinceLatest, setTimeSinceLatest] = useState(0)
  const [timeSinceActive, setTimeSinceActive] = useState(0)

  useEffect(() => {
    function updateTimes() {
      const now = Date.now()
      setTimeSinceLatest(Math.max(0, Math.floor((now - new Date(token.latestBuy).getTime()) / 1000)))
      setTimeSinceActive(Math.max(0, Math.floor((now - new Date(token.activeSince).getTime()) / 60000)))
    }
    updateTimes()
    const interval = setInterval(updateTimes, 1000)
    return () => clearInterval(interval)
  }, [token.latestBuy, token.activeSince])

  return (
    <Card className="hover:shadow-lg transition-shadow animate-in fade-in zoom-in duration-300">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-xl font-bold">
          {token.symbol || `${token.address.slice(0, 4)}...${token.address.slice(-4)}`}
        </CardTitle>
        <Badge 
          variant={token.clusterSize >= 3 ? "default" : "secondary"} 
          className={token.clusterSize >= 3 ? "bg-green-500 hover:bg-green-600 text-white" : "bg-orange-500 hover:bg-orange-600 text-white"}
        >
          🔥 {token.clusterSize} Top KOLs
        </Badge>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          <div className="text-sm text-muted-foreground flex justify-between">
            <span>Active {timeSinceActive}m ago</span>
            <span>Latest {timeSinceLatest}s ago</span>
          </div>
          
          {token.kolDetails.some(k => k.farmerRiskLevel === 'medium') && (
            <div className="flex items-center gap-1 text-xs text-amber-600 bg-amber-50 px-2 py-1 rounded">
              <AlertTriangle className="h-3 w-3" />
              <span>Contains flagged KOL(s) — verify manually</span>
            </div>
          )}

          <div>
            <p className="text-sm font-medium mb-1">Buyers:</p>
            <div className="flex flex-wrap gap-1">
              {token.kolDetails.map((kol, i) => (
                <Badge
                  key={i}
                  variant="outline"
                  className={cn(
                    "text-xs",
                    kol.farmerRiskLevel === 'medium' && "border-amber-400 bg-amber-50 text-amber-700",
                    kol.farmerRiskLevel === 'high' && "border-red-400 bg-red-50 text-red-700"
                  )}
                  title={
                    kol.farmerRiskLevel !== 'low'
                      ? `Farmer risk: ${kol.farmerRiskScore} (${kol.farmerRiskLevel})`
                      : undefined
                  }
                >
                  {kol.farmerRiskLevel === 'medium' && (
                    <AlertTriangle className="h-3 w-3 text-amber-500 mr-0.5" />
                  )}
                  {kol.farmerRiskLevel === 'high' && (
                    <ShieldAlert className="h-3 w-3 text-red-500 mr-0.5" />
                  )}
                  {kol.name}
                </Badge>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 text-sm">
            <div className="flex items-center gap-1">
              <TrendingUp className="h-4 w-4" />
              <span>Avg Rank: #{Math.round(token.avgRank)}</span>
            </div>
            {token.totalPnl !== undefined && (
              <div className="text-right font-medium text-green-600">
                +${token.totalPnl.toLocaleString()}
              </div>
            )}
          </div>

          <div className="flex gap-2 pt-2">
            <a 
              href={`https://dexscreener.com/solana/${token.address}`} 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-xs flex items-center gap-1 text-blue-500 hover:underline"
            >
              DexScreener <ExternalLink className="h-3 w-3" />
            </a>
            <a 
              href={`https://solscan.io/token/${token.address}`} 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-xs flex items-center gap-1 text-blue-500 hover:underline"
            >
              Solscan <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
