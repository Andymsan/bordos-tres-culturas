<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.44.0" styleCategories="Symbology">
 <pipe>
  <rasterrenderer type="singlebandpseudocolor" band="1" opacity="1" alphaBand="-1" classificationMin="2010" classificationMax="2020" nodataColor="">
   <rasterTransparency/>
   <minMaxOrigin><limits>None</limits><extent>WholeRaster</extent><statAccuracy>Estimated</statAccuracy><cumulativeCutLower>0.02</cumulativeCutLower><cumulativeCutUpper>0.98</cumulativeCutUpper><stdDevFactor>2</stdDevFactor></minMaxOrigin>
   <rastershader>
    <colorrampshader colorRampType="INTERPOLATED" classificationMode="1" clip="0" minimumValue="2010" maximumValue="2020" labelPrecision="0">
     <item value="2010.0" color="#440154" alpha="255" label="2010 msnm (MDE)"/>
     <item value="2011.0" color="#482878" alpha="255" label="2011"/>
     <item value="2012.0" color="#3e4989" alpha="255" label="2012"/>
     <item value="2013.0" color="#31688e" alpha="255" label="2013"/>
     <item value="2014.0" color="#26828e" alpha="255" label="2014"/>
     <item value="2015.0" color="#1f9e89" alpha="255" label="2015"/>
     <item value="2016.0" color="#35b779" alpha="255" label="2016"/>
     <item value="2017.0" color="#6ece58" alpha="255" label="2017"/>
     <item value="2018.0" color="#b5de2b" alpha="255" label="2018"/>
     <item value="2020.0" color="#fde725" alpha="255" label="2020 o más"/>
    </colorrampshader>
   </rastershader>
  </rasterrenderer>
  <brightnesscontrast brightness="0" contrast="0" gamma="1"/>
  <huesaturation saturation="0" grayscaleMode="0" invertColors="0" colorizeOn="0" colorizeRed="255" colorizeGreen="128" colorizeBlue="128" colorizeStrength="100"/>
  <rasterresampler maxOversampling="2" zoomedInResampler="bilinear"/>
 </pipe>
 <blendMode>0</blendMode>
</qgis>
