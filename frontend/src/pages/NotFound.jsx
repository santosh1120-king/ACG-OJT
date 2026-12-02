import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import Button from '../components/ui/Button';
import { EmptyState } from '../components/ui/States';

/** Shown for any URL that is not a page, instead of silently redirecting. */
export default function NotFound() {
  return (
    <EmptyState icon={Compass} title="Page not found" message="That address does not match any page. It may have moved, or the link may be mistyped."
      className="py-24" action={<Link to="/dashboard"><Button variant="primary">Back to dashboard</Button></Link>} />
  );
}
