import { Tabs } from "radix-ui";
import { useMe } from "../auth/useMe";

const triggerClass =
  "border-b-2 border-transparent px-3 py-1 data-[state=active]:border-accent data-[state=active]:text-accent";

export default function AdminPage() {
  const { data: me } = useMe();
  if (!me) return null;
  if (!me.is_admin) {
    return (
      <main className="mx-auto mt-8 max-w-3xl p-4">
        <p>Not allowed</p>
      </main>
    );
  }
  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Admin</h1>
      <Tabs.Root defaultValue="connections">
        <Tabs.List className="mb-4 flex gap-2 border-b border-line">
          <Tabs.Trigger value="connections" className={triggerClass}>
            Connection dashboard
          </Tabs.Trigger>
          <Tabs.Trigger value="federation" className={triggerClass}>
            Federation traffic info/statistics
          </Tabs.Trigger>
        </Tabs.List>
        <Tabs.Content value="connections" />
        <Tabs.Content value="federation" />
      </Tabs.Root>
    </main>
  );
}
