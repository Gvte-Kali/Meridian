# Format d’archive Meridian v1

L’extension est `.meridian`. Le préfixe public est la signature ASCII `MERIDIAN` suivie de l’octet `0x01`, d’un sel aléatoire de 16 octets et d’un nonce aléatoire de 12 octets. L’ensemble forme les données associées authentifiées.

Le contenu après le préfixe est chiffré par AES-256-GCM et se termine par le tag GCM de 16 octets. La clé de 32 octets est dérivée du mot de passe encodé en UTF-8 par scrypt, paramètres N=65 536, r=8 et p=1. Les mots de passe et clés dérivées ne figurent pas dans le format.

Le contenu UTF-8 déchiffré est un objet JSON avec les clés `metadata`, `tables` et `settings`. Le manifeste indique la version de Meridian, le niveau de schéma, la date UTC et le groupe exporté. Les tables contiennent des enregistrements JSON PostgreSQL sérialisés sans perte de précision numérique. Les métadonnées et les réglages confidentiels sont dans la partie chiffrée.

La v1 est bornée à 8 Mio, sans compression. L’aperçu exige un tag valide avant interprétation du manifeste. La restauration valide une liste fermée de tables et transmet leurs lignes en paramètres à PostgreSQL. Le format n’accepte ni chemin, ni lien symbolique, ni programme, ni SQL provenant de l’archive.
