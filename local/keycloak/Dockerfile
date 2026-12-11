FROM quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43
USER root
RUN mkdir -p /opt/keycloak/data/h2 && chown 1000:0 /opt/keycloak/data/h2
USER 1000
COPY lighthouse-realm.json /opt/keycloak/data/import/lighthouse-realm.json
