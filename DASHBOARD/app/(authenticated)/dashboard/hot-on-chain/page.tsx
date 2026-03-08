import { HotTokenList } from "@/components/HotTokenList"

export default function HotOnChainPage() {
  return (
    <div className="container mx-auto max-w-7xl">
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight">Hot On-Chain 🔥</h1>
        <p className="text-muted-foreground mt-2">
          Real-time view of high-conviction signals from top smart money clusters.
        </p>
      </div>
      <HotTokenList />
    </div>
  )
}
