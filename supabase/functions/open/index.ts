// open: email links lead here, because mail apps do not open tidings:// links themselves.
// It sends the phone on to the app screen named in ?to=, for example event/<id>.
// Only known app screens are allowed (appPath), so this can never redirect to a website.
// Public: no sign-in needed, it reads and writes nothing.
import { appPath } from '../_shared/delivery.ts';

Deno.serve((req) => {
  const to = appPath(new URL(req.url).searchParams.get('to'));
  if (!to) {
    return new Response('This link is not valid. Open Tidings to see your updates.', {
      status: 400,
      headers: { 'Content-Type': 'text/plain; charset=utf-8' },
    });
  }
  return new Response(null, { status: 302, headers: { Location: `tidings://${to}` } });
});
