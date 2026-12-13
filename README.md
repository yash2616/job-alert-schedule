# Job Alert scheduler and results page

The private checker is started by the external 30-minute scheduler during the
configured daytime window. This public repository contains only its workflow
and the renderer for public job-listing fields.

**Found jobs:** https://yash2616.github.io/job-alert-schedule/

The page is rebuilt after each successful check. It shows saved, non-dismissed
alerts after current title exclusions, with company, title, location,
discovery time, and an apply link. The
checker configuration, notification topic, and referral searches are not
published. Use the [Actions history](https://github.com/yash2616/job-alert-schedule/actions)
to see check runs.
