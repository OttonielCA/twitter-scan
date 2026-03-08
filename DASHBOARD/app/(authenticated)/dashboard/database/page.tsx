import { fetchData } from '@/app/actions'
import { DashboardClient } from '@/components/DashboardClient'

export const dynamic = 'force-dynamic'

const ALLOWED_TABS = ['kol_profiles', 'leaderboard_daily', 'leaderboard_weekly', 'leaderboard_monthly', 'trades']

export default async function DatabasePage(props: { searchParams: Promise<{ tab?: string }> }) {
  const searchParams = await props.searchParams
  const rawTab = searchParams.tab || 'kol_profiles'
  const tab = ALLOWED_TABS.includes(rawTab) ? rawTab : 'kol_profiles'
  let data: any[] = []
  try {
    data = (await fetchData(tab)) || []
  } catch (e) {
    console.error(e)
  }

  return (
    <div className="container mx-auto py-10">
      <DashboardClient table={tab} data={data} />
    </div>
  )
}
