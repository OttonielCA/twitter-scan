export default function LandingPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-50 to-slate-100">
      <div className="text-center">
        <h1 className="text-4xl font-bold mb-4">Turbomarkets</h1>
        <p className="text-muted-foreground">Real-time Hot On-Chain Analysis</p>
        <a 
          href="/login" 
          className="mt-6 inline-block px-6 py-3 bg-primary text-primary-foreground rounded-md hover:bg-primary/90 transition-colors"
        >
          Get Started
        </a>
      </div>
    </div>
  )
}
