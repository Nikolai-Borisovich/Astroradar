/* Долготы Солнца, Луны, Меркурия, Венеры, Марса и Асцендента.
   Та же схема, что в engine.js: геоцентрические эклиптические долготы
   astronomy-engine и Асцендент по местному звёздному времени. */

#include "astronomy.h"

#include <math.h>

static double norm360(double lon)
{
    double value = fmod(lon, 360.0);
    if (value < 0.0)
        value += 360.0;
    return value;
}

static int failed_vector(astro_vector_t vector)
{
    return vector.status != ASTRO_SUCCESS;
}

static double mean_obliquity_deg(double tt)
{
    double t = tt / 36525.0;
    double asec =
        (((( - 0.0000000434 * t
        - 0.000000576 ) * t
        + 0.00200340 ) * t
        - 0.0001831 ) * t
        - 46.836769 ) * t + 84381.406;
    return asec / 3600.0;
}

static double true_obliquity_deg(astro_time_t *time)
{
    /* Как Astronomy.e_tilt в браузере: средний наклон плюс нутация eps. */
    if (isnan(time->eps))
        Astronomy_SiderealTime(time);
    return mean_obliquity_deg(time->tt) + time->eps / 3600.0;
}

static double planet_longitude(astro_body_t body, astro_time_t time)
{
    astro_vector_t geo = Astronomy_GeoVector(body, time, ABERRATION);
    astro_ecliptic_t ecliptic;

    if (failed_vector(geo))
        return NAN;
    ecliptic = Astronomy_Ecliptic(geo);
    if (ecliptic.status != ASTRO_SUCCESS)
        return NAN;
    return norm360(ecliptic.elon);
}

static double ascendant_longitude(astro_time_t time, double lat, double lon)
{
    double gast = Astronomy_SiderealTime(&time);
    double lst = fmod(gast + lon / 15.0, 24.0);
    double ramc;
    double eps;
    double phi;
    double asc;

    if (lst < 0.0)
        lst += 24.0;
    ramc = lst * 15.0 * DEG2RAD;
    eps = true_obliquity_deg(&time) * DEG2RAD;
    phi = lat * DEG2RAD;
    asc = atan2(
        cos(ramc),
        -(sin(ramc) * cos(eps) + tan(phi) * sin(eps))
    );
    return norm360(asc * RAD2DEG);
}

double horo_ut_from_utc(int year, int month, int day, int hour, int minute, double second)
{
    astro_time_t time = Astronomy_MakeTime(year, month, day, hour, minute, second);
    return time.ut;
}

int horo_longitudes_ut(double ut, double lat, double lon, double *out)
{
    astro_time_t time = Astronomy_TimeFromDays(ut);
    astro_ecliptic_t sun = Astronomy_SunPosition(time);
    astro_spherical_t moon = Astronomy_EclipticGeoMoon(time);

    if (out == NULL)
        return 1;
    if (sun.status != ASTRO_SUCCESS || moon.status != ASTRO_SUCCESS)
        return 2;

    out[0] = norm360(sun.elon);
    out[1] = norm360(moon.lon);
    out[2] = planet_longitude(BODY_MERCURY, time);
    out[3] = planet_longitude(BODY_VENUS, time);
    out[4] = planet_longitude(BODY_MARS, time);
    out[5] = ascendant_longitude(time, lat, lon);

    if (isnan(out[2]) || isnan(out[3]) || isnan(out[4]) || isnan(out[5]))
        return 3;
    return 0;
}
