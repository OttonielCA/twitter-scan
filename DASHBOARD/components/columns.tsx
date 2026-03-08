'use client'

import { ColumnDef } from '@tanstack/react-table'
import { KolProfile, LeaderboardEntry, Trade } from '@/types'
import { ActionCell } from '@/components/ActionCell'

const formatDate = (date: string | number | null) => {
  if (!date) return '-'
  return new Date(date).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

export const getKolProfileColumns = (
  onEdit: (row: KolProfile) => void,
  onDelete: (row: KolProfile) => void
): ColumnDef<KolProfile>[] => [
  { accessorKey: 'wallet', header: 'Wallet' },
  { accessorKey: 'display_name', header: 'Display Name' },
  { accessorKey: 'twitter_handle', header: 'Twitter Handle' },
  { accessorKey: 'twitter_link', header: 'Twitter Link' },
  { accessorKey: 'twitter_id', header: 'Twitter ID' },
  {
    id: 'actions',
    cell: ({ row }) => (
      <ActionCell row={row.original} onEdit={onEdit} onDelete={onDelete} />
    ),
  },
]

export const getLeaderboardColumns = (
  onEdit: (row: LeaderboardEntry) => void,
  onDelete: (row: LeaderboardEntry) => void
): ColumnDef<LeaderboardEntry>[] => [
  { accessorKey: 'rank', header: 'Rank' },
  { accessorKey: 'wallet', header: 'Wallet' },
  { accessorKey: 'display_name', header: 'Name' },
  { accessorKey: 'pnl_usd', header: 'PnL (USD)' },
  { accessorKey: 'pnl_sol', header: 'PnL (SOL)' },
  { accessorKey: 'buys', header: 'Buys' },
  { accessorKey: 'sells', header: 'Sells' },
  { 
    accessorKey: 'scrape_time', 
    header: 'Scrape Time',
    cell: ({ row }) => formatDate(row.getValue('scrape_time'))
  },
  {
    id: 'actions',
    cell: ({ row }) => (
      <ActionCell row={row.original} onEdit={onEdit} onDelete={onDelete} />
    ),
  },
]

export const getTradeColumns = (
  onEdit: (row: Trade) => void,
  onDelete: (row: Trade) => void,
  kolMap: Record<string, string> = {}
): ColumnDef<Trade>[] => [
  { 
    accessorKey: 'timestamp', 
    header: 'Time',
    cell: ({ row }) => formatDate(row.getValue('timestamp'))
  },
  {
    id: 'kol_name',
    header: 'KOL Name',
    cell: ({ row }) => {
      const wallet = row.getValue('wallet_address') as string
      return <span className="font-medium text-blue-600">{kolMap[wallet] || '-'}</span>
    }
  },
  { accessorKey: 'wallet_address', header: 'Wallet', cell: ({ row }) => <span className="truncate max-w-[150px] block" title={row.getValue('wallet_address')}>{row.getValue('wallet_address')}</span> },
  { 
    accessorKey: 'spl_direction', 
    header: 'Direction', 
    cell: ({ row }) => {
      const val = row.getValue('spl_direction') as string
      const isBuy = val === 'Buy'
      return <span className={isBuy ? 'text-green-600 font-bold' : 'text-red-600 font-bold'}>{val}</span>
    }
  },
  { accessorKey: 'dex', header: 'DEX' },
  { accessorKey: 'out_token_symbol', header: 'Out Token' },
  { accessorKey: 'out_amount', header: 'Out Amount' },
  { accessorKey: 'in_token_symbol', header: 'In Token' },
  { accessorKey: 'in_amount', header: 'In Amount' },
  { accessorKey: 'sol_change', header: 'SOL Change' },
  { 
    accessorKey: 'signature', 
    header: 'Signature', 
    cell: ({ row }) => <span className="truncate max-w-[100px] block" title={row.getValue('signature') as string}>{row.getValue('signature')}</span> 
  },
  {
    id: 'actions',
    cell: ({ row }) => (
      <ActionCell row={row.original} onEdit={onEdit} onDelete={onDelete} />
    ),
  },
]
