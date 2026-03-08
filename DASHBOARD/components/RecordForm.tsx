'use client'

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

interface FieldSchema {
  name: string
  type: 'text' | 'number' | 'boolean' | 'json' | 'datetime'
  label: string
  required?: boolean
}

interface RecordFormProps {
  schema: FieldSchema[]
  initialData?: any
  onSubmit: (data: any) => void
  onCancel: () => void
  loading?: boolean
}

export function RecordForm({ schema, initialData, onSubmit, onCancel, loading }: RecordFormProps) {
  const [formData, setFormData] = useState<any>({})

  useEffect(() => {
    if (initialData) {
      // Pre-process data if needed (e.g., stringify JSON)
      const processed = { ...initialData }
      schema.forEach(field => {
        if (field.type === 'json' && typeof processed[field.name] === 'object') {
          processed[field.name] = JSON.stringify(processed[field.name], null, 2)
        }
        if (field.type === 'datetime' && processed[field.name]) {
          // Format ISO string to datetime-local format (YYYY-MM-DDTHH:mm)
          try {
            const date = new Date(processed[field.name])
            if (!isNaN(date.getTime())) {
              processed[field.name] = date.toISOString().slice(0, 16)
            }
          } catch {}
        }
      })
      setFormData(processed)
    } else {
      setFormData({})
    }
  }, [initialData, schema])

  const handleChange = (name: string, value: any) => {
    setFormData((prev: any) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    // Post-process (parse JSON)
    const finalData = { ...formData }
    try {
      schema.forEach(field => {
        if (field.type === 'json' && finalData[field.name]) {
          finalData[field.name] = JSON.parse(finalData[field.name])
        }
        if (field.type === 'number') {
          const val = finalData[field.name]
          if (val === '' || val === undefined || val === null) {
            finalData[field.name] = null
          } else {
            const num = Number(val)
            if (isNaN(num)) {
              throw new Error(`Invalid number for ${field.label}`)
            }
            finalData[field.name] = num
          }
        }
      })
      onSubmit(finalData)
    } catch (err) {
      alert('Invalid JSON or data format')
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {schema.map((field) => (
        <div key={field.name} className="space-y-2">
          <Label htmlFor={field.name}>{field.label}</Label>
          {field.type === 'boolean' ? (
            <div className="flex items-center space-x-2">
              <input
                type="checkbox"
                id={field.name}
                checked={!!formData[field.name]}
                onChange={(e) => handleChange(field.name, e.target.checked)}
                className="h-4 w-4 rounded border-gray-300"
              />
              <span>{field.label}</span>
            </div>
          ) : field.type === 'json' ? (
            <Textarea
              id={field.name}
              value={formData[field.name] || ''}
              onChange={(e) => handleChange(field.name, e.target.value)}
              placeholder="{}"
              className="font-mono text-sm"
              rows={5}
            />
          ) : (
            <Input
              id={field.name}
              type={field.type === 'number' ? 'number' : field.type === 'datetime' ? 'datetime-local' : 'text'}
              value={formData[field.name] || ''}
              onChange={(e) => handleChange(field.name, e.target.value)}
              required={field.required}
              step={field.type === 'number' ? 'any' : undefined}
            />
          )}
        </div>
      ))}
      <div className="flex justify-end space-x-2 pt-4">
        <Button type="button" variant="outline" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={loading}>
          {loading ? 'Saving...' : 'Save'}
        </Button>
      </div>
    </form>
  )
}
