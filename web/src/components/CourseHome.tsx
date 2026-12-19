import { lessonStats, nextLesson } from "../lessons/progress";
import { useCourse } from "../lessons/store";
import { pick } from "../lessons/types";
import { useStore } from "../store";
import { useT } from "./useT";

export function CourseHome() {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const { bundle, progress, openLesson } = useCourse();
  if (!bundle) return <div className="course-home"><span className="spinner" /></div>;
  const upNext = nextLesson(bundle, progress);

  return (
    <div className="course-home" data-testid="course-home">
      <div className="course-hero">
        <h2>{t("course.heading")}</h2>
        <p>{t("course.intro")}</p>
        {upNext ? (
          <button className="primary" onClick={() => openLesson(upNext)} data-testid="continue">
            {t("course.continue")} →
          </button>
        ) : (
          <p className="done-all">🎉 {t("course.allDone")}</p>
        )}
      </div>
      {bundle.units.map((unit) => (
        <section key={unit.id} className="unit">
          <h3>{pick(unit.title, lang)}</h3>
          <p className="muted">{pick(unit.summary, lang)}</p>
          <ol className="lesson-cards">
            {unit.lessons.map((lesson) => {
              const stats = lessonStats(progress, lesson.id, lesson.steps.length);
              return (
                <li key={lesson.id}>
                  <button className={`lesson-card ${stats.complete ? "complete" : ""}`} onClick={() => openLesson(lesson.id)}
                    data-testid={`lesson-${lesson.id}`}>
                    <span className="lesson-title">{stats.complete ? "✓ " : ""}{pick(lesson.title, lang)}</span>
                    <span className="muted">{pick(lesson.summary, lang)}</span>
                    <span className="lesson-meta">
                      <progress max={stats.total} value={stats.done} />
                      {t("course.steps", { done: stats.done, total: stats.total })} · {stats.done === 0 ? t("course.start") : stats.complete ? t("course.review") : t("course.continue")}
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </div>
  );
}
