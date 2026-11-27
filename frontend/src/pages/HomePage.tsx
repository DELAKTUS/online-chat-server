import { useMe } from "../auth/useMe";

export default function HomePage() {
  const { data: me } = useMe();

  return <main className="p-4">Signed in as {me?.username}</main>;
}
