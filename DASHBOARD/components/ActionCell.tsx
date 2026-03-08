'use client'

import { Button } from '@/components/ui/button'
import { Pencil, Trash } from 'lucide-react'

interface ActionCellProps<T> {
  row: T
  onEdit: (row: T) => void
  onDelete: (row: T) => void
}

export function ActionCell<T>({ row, onEdit, onDelete }: ActionCellProps<T>) {
  return (
    <div className="flex space-x-2">
      <Button variant="ghost" size="icon" onClick={() => onEdit(row)} aria-label="Edit record">
        <Pencil className="h-4 w-4" />
      </Button>
      <Button variant="ghost" size="icon" className="text-red-500" onClick={() => onDelete(row)} aria-label="Delete record">
        <Trash className="h-4 w-4" />
      </Button>
    </div>
  )
}
