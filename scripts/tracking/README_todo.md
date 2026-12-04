# Yapılacaklar

- [ ] Operatörün seçtiği aracı ByteTrack'in kareler arasında atadığı ID'den ayrı tut.
- [ ] Takibi `Takipte → Geçici kayıp → Yeniden seçim` durumlarıyla göster. Eşleşme belirsizse operatörden onay al. Sabit konum hedefi zaten gönderildiyse kayıp durumunda konum tutmaya geçişi Gazebo'da dene.
- [ ] Aynı Gazebo kaydında ham YOLO kutularıyla ByteTrack çıktısını karşılaştır. Algılama boşluklarını, ID değişimlerini ve yanlış araç eşleşmelerini ayrı ayrı say.
- [ ] Kısa algılama boşlukları için `track_buffer` ayarını, kamera hareketi ve görünüş eşleştirmesi için BoT-SORT seçeneklerini aynı kayıtta değerlendir.
- [ ] Aynı renkte iki araba ve kısa süreli örtüşme içeren bir Gazebo kaydıyla yeniden seçim davranışını sınayarak yanlış eşleşmeleri ölç.
