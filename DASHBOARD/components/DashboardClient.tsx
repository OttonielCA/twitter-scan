'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { createClient } from '@/lib/supabaseClient'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { DataTable } from '@/components/DataTable'
import { getKolProfileColumns, getLeaderboardColumns, getTradeColumns } from '@/components/columns'
import { SCHEMAS } from '@/lib/schemas'
import { RecordForm } from '@/components/RecordForm'
import { createRecord, updateRecord, deleteRecord, fetchData } from '@/app/actions'
import { Plus } from 'lucide-react'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'

interface DashboardClientProps {
  table: string
  data: any[]
}

export function DashboardClient({ table, data }: DashboardClientProps) {
  const router = useRouter()
  const [tableData, setTableData] = useState(data)
  const [editingRow, setEditingRow] = useState<any | null>(null)
  const [deletingRow, setDeletingRow] = useState<any | null>(null)
  const [isCreateOpen, setIsCreateOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [isMounted, setIsMounted] = useState(false)
  const [kolMap, setKolMap] = useState<Record<string, string>>({})
  
  // Stable supabase client instance
  const [supabase] = useState(() => createClient())

  useEffect(() => {
    setIsMounted(true)
    // Fetch profiles for lookup map
    const loadProfiles = async () => {
      try {
        const profiles = await fetchData('kol_profiles')
        if (profiles) {
          const map: Record<string, string> = {}
          profiles.forEach((p: any) => {
            if (p.wallet && p.display_name) {
              map[p.wallet] = p.display_name
            }
          })
          setKolMap(map)
        }
      } catch (err) {
        console.error('Failed to load profiles map', err)
      }
    }
    loadProfiles()
  }, [])

  // Update local state when prop data changes (tab switch or refresh)
  useEffect(() => {
    setTableData(data)
  }, [data])

  // Re-fetch fresh data and set up realtime subscription when viewing trades
  useEffect(() => {
    if (table !== 'trades') return

    // Re-fetch fresh trades data from server to avoid stale props
    const refreshTrades = async () => {
      try {
        const freshData = await fetchData('trades')
        if (freshData) setTableData(freshData)
      } catch (err) {
        console.error('Failed to refresh trades', err)
      }
    }
    refreshTrades()

    const channel = supabase
      .channel('realtime-trades-dashboard')
      .on(
        'postgres_changes',
        {
          event: 'INSERT',
          schema: 'public',
          table: 'trades',
        },
        (payload) => {
          console.log('Realtime update received:', payload)
          setTableData((prev) => [payload.new, ...prev])
        }
      )
      .subscribe((status) => {
        console.log('Realtime subscription status:', status)
      })

    return () => {
      supabase.removeChannel(channel)
    }
  }, [table, supabase])

  if (!isMounted) {
    return <div className="p-4">Loading dashboard...</div>
  }

  const handleTabChange = (value: string) => {
    router.push(`/database?tab=${value}`)
  }

  const handleEdit = (row: any) => {
    setEditingRow(row)
  }

  const handleDeleteClick = (row: any) => {
    setDeletingRow(row)
  }

  const refreshData = async () => {
    try {
      const freshData = await fetchData(table)
      if (freshData) setTableData(freshData)
    } catch (err) {
      console.error('Failed to refresh data', err)
    }
  }

  const handleDeleteConfirm = async () => {
    if (!deletingRow) return
    try {
      setLoading(true)
      let match = {}
      if (table === 'kol_profiles') match = { wallet: deletingRow.wallet }
      else if (table === 'trades') match = { id: deletingRow.id }
      else if (table.startsWith('leaderboard')) match = { wallet: deletingRow.wallet, scrape_time: deletingRow.scrape_time }

      await deleteRecord(table, match)
      setDeletingRow(null)
      await refreshData()
    } catch (error) {
      alert('Failed to delete record')
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async (formData: any) => {
    try {
      setLoading(true)
      await createRecord(table, formData)
      setIsCreateOpen(false)
      await refreshData()
    } catch (error) {
      alert('Failed to create record')
    } finally {
      setLoading(false)
    }
  }

  const handleUpdate = async (formData: any) => {
    if (!editingRow) return
    try {
      setLoading(true)
      let match = {}
      if (table === 'kol_profiles') match = { wallet: editingRow.wallet }
      else if (table === 'trades') match = { id: editingRow.id }
      else if (table.startsWith('leaderboard')) match = { wallet: editingRow.wallet, scrape_time: editingRow.scrape_time }

      await updateRecord(table, match, formData)
      setEditingRow(null)
      await refreshData()
    } catch (error) {
      alert('Failed to update record')
    } finally {
      setLoading(false)
    }
  }

  const getColumns = () => {
    if (table === 'kol_profiles') return getKolProfileColumns(handleEdit, handleDeleteClick)
    if (table.startsWith('leaderboard')) return getLeaderboardColumns(handleEdit, handleDeleteClick)
    if (table === 'trades') return getTradeColumns(handleEdit, handleDeleteClick, kolMap)
    return []
  }

  const getSchema = () => {
    return SCHEMAS[table] || []
  }

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-bold capitalize">{table.replaceAll('_', ' ')}</h2>
        <Button onClick={() => setIsCreateOpen(true)}>
          <Plus className="mr-2 h-4 w-4" /> Add Record
        </Button>
      </div>

      <Tabs value={table} onValueChange={handleTabChange} className="w-full">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="kol_profiles">Profiles</TabsTrigger>
          <TabsTrigger value="leaderboard_daily">Daily</TabsTrigger>
          <TabsTrigger value="leaderboard_weekly">Weekly</TabsTrigger>
          <TabsTrigger value="leaderboard_monthly">Monthly</TabsTrigger>
          <TabsTrigger value="trades">Trades</TabsTrigger>
        </TabsList>
      </Tabs>

      {table === 'trades' && (
        <div className="bg-blue-50 border border-blue-200 text-blue-700 px-4 py-2 rounded-md text-sm">
          💡 Refresh the page to see real-time updates
        </div>
      )}

      <div className="bg-white rounded-md shadow p-4">
        <DataTable columns={getColumns()} data={tableData} />
      </div>

      {/* Create Modal */}
      <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Create New Record</DialogTitle>
            <DialogDescription>Enter the details for the new record.</DialogDescription>
          </DialogHeader>
          <RecordForm
            schema={getSchema()}
            onSubmit={handleCreate}
            onCancel={() => setIsCreateOpen(false)}
            loading={loading}
          />
        </DialogContent>
      </Dialog>

      {/* Edit Modal */}
      <Dialog open={!!editingRow} onOpenChange={(open) => !open && setEditingRow(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Edit Record</DialogTitle>
            <DialogDescription>Update the record details.</DialogDescription>
          </DialogHeader>
          {editingRow && (
            <RecordForm
              schema={getSchema()}
              initialData={editingRow}
              onSubmit={handleUpdate}
              onCancel={() => setEditingRow(null)}
              loading={loading}
            />
          )}
        </DialogContent>
      </Dialog>

      {/* Delete Alert */}
      <AlertDialog open={!!deletingRow} onOpenChange={(open) => !open && setDeletingRow(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Are you sure?</AlertDialogTitle>
            <AlertDialogDescription>
              This action cannot be undone. This will permanently delete the record.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={handleDeleteConfirm} className="bg-red-600 hover:bg-red-700">
              {loading ? 'Deleting...' : 'Delete'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
