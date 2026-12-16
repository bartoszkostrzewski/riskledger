# Certyfikaty urzędu znacznika czasu (TSA)

Plik `tsa-ca.pem` – certyfikat(y) PEM, którymi sprawdzamy podpis tokenów RFC 3161 (zmienna `TSA_CERT_FILE`).
Może zawierać kilka certyfikatów: certyfikat CA urzędu i/lub sam certyfikat TSA.

Plik zawiera certyfikat głównego CA FreeTSA (`cacert.pem`) i certyfikat TSA (`tsa.crt`) pobrane 2026-12-16.

Domyślny TSA to FreeTSA (`https://freetsa.org/tsr`); jego certyfikaty publikuje sam urząd
(`https://freetsa.org/files/cacert.pem` i `https://freetsa.org/files/tsa.crt`). Przy zmianie `TSA_URL`
podmień ten plik na certyfikaty nowego urzędu.
